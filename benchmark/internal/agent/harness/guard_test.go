package harness

import (
	"context"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/command"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"
)

// recordingShell keeps every command and returns a fixed result.
type recordingShell struct {
	specs  []command.Spec
	result command.Result
}

func (s *recordingShell) Exec(_ context.Context, spec command.Spec) (command.Result, error) {
	s.specs = append(s.specs, spec)
	return s.result, nil
}

func TestGuardedShellPrefixesOnlyBashCommands(t *testing.T) {
	inner := &recordingShell{}
	shell := &guardedShell{Shell: inner, patchCheck: true, dryRun: true}
	ctx := context.Background()

	_, err := shell.Exec(ctx, command.Spec{Program: "bash", Args: []string{"-lc", "kubectl get pods"}})
	require.NoError(t, err)
	_, err = shell.Exec(ctx, command.Spec{Program: "bash", Args: []string{"-lc", "kubectl apply -f x.yaml"}})
	require.NoError(t, err)
	_, err = shell.Exec(ctx, command.Spec{Program: "cat", Args: []string{"--", "x.yaml"}})
	require.NoError(t, err)

	require.Len(t, inner.specs, 4, "install once, two guarded commands, one passed through")
	assert.Equal(t, guardScript, inner.specs[0].Env[guardContentEnv])
	assert.Equal(t, "-lc", inner.specs[1].Args[0])
	assert.Equal(t, guardFunction+"; export HARNESS_PATCH_CHECK=1; export HARNESS_DRY_RUN=1\nkubectl get pods", inner.specs[1].Args[1])
	assert.True(t, strings.HasSuffix(inner.specs[2].Args[1], "\nkubectl apply -f x.yaml"))
	assert.Equal(t, command.Spec{Program: "cat", Args: []string{"--", "x.yaml"}}, inner.specs[3])
}

func TestGuardToolRecordsAndRemovesMarkers(t *testing.T) {
	inner := &recordingShell{result: command.Result{ExitCode: 1, Stderr: "Error from server (Invalid): bad\n" + guardMarker + dryRunMechanism + "\n"}}
	tools, err := common.NewSandboxTools(inner, common.Config{MaxTurns: 1, MaxToolCalls: 1})
	require.NoError(t, err)
	recorder := common.NewRecorder(dryRunMechanism)
	tool := guardTool{Tool: tools[0], recorder: recorder}

	result := tool.Execute(context.Background(), bashCall("kubectl apply -f x.yaml"))

	assert.NotContains(t, result.Content, guardMarker)
	assert.Contains(t, result.Content, "Error from server (Invalid): bad")
	assert.NotContains(t, result.Details.(common.CommandEvidence).Stderr, guardMarker)
	firings := recorder.Firings()
	require.Len(t, firings, 1)
	assert.Equal(t, dryRunMechanism, firings[0].Mechanism)
}

func TestGuardToolLeavesOtherResultsAlone(t *testing.T) {
	inner := &recordingShell{result: command.Result{Stdout: "pod/a\n"}}
	tools, err := common.NewSandboxTools(inner, common.Config{MaxTurns: 1, MaxToolCalls: 1})
	require.NoError(t, err)
	recorder := common.NewRecorder(dryRunMechanism)

	result := guardTool{Tool: tools[0], recorder: recorder}.Execute(context.Background(), inference.ToolCall{Name: "bash", Arguments: `{"command":"kubectl get pods"}`})
	assert.Contains(t, result.Content, "pod/a")
	assert.Empty(t, recorder.Firings())
}

// fakeKubectl logs its arguments and stdin and fails a server dry-run when
// FAKE_DRY_RUN_FAILS is set, or a client dry-run when FAKE_PARSE_FAILS is set.
const fakeKubectl = `#!/bin/sh
echo "$*" >> "$FAKE_LOG"
case "$*" in
  *--dry-run=server*) if [ -n "$FAKE_DRY_RUN_FAILS" ]; then echo "Error from server (Invalid): spec.replicas: Invalid value" >&2; exit 1; fi ;;
  *--dry-run=client*) if [ -n "$FAKE_PARSE_FAILS" ]; then echo "error: unable to parse \"x: [\": yaml: line 1: did not find expected node content" >&2; exit 1; fi ;;
esac
if [ "$1" = apply ]; then cat >> "$FAKE_LOG"; fi
echo ok
`

type guardRun struct {
	stdout, stderr string
	code           int
	calls          []string
}

func runGuard(t *testing.T, env []string, stdin string, args ...string) guardRun {
	t.Helper()
	python, err := exec.LookPath("python3")
	if err != nil {
		t.Skip("python3 is not installed")
	}
	dir := t.TempDir()
	kubectl := filepath.Join(dir, "kubectl")
	require.NoError(t, os.WriteFile(kubectl, []byte(fakeKubectl), 0o755))
	log := filepath.Join(dir, "log")
	script := filepath.Join(dir, "guard.py")
	require.NoError(t, os.WriteFile(script, []byte(guardScript), 0o644))

	cmd := exec.CommandContext(t.Context(), python, append([]string{"-I", script}, args...)...)
	cmd.Env = append([]string{"HARNESS_KUBECTL=" + kubectl, "FAKE_LOG=" + log, "PATH=" + os.Getenv("PATH")}, env...)
	cmd.Stdin = strings.NewReader(stdin)
	var stdout, stderr strings.Builder
	cmd.Stdout, cmd.Stderr = &stdout, &stderr
	code := 0
	if err := cmd.Run(); err != nil {
		var exitErr *exec.ExitError
		require.ErrorAs(t, err, &exitErr)
		code = exitErr.ExitCode()
	}
	logged, _ := os.ReadFile(log)
	return guardRun{stdout: stdout.String(), stderr: stderr.String(), code: code, calls: strings.Split(strings.TrimSpace(string(logged)), "\n")}
}

var bothOn = []string{"HARNESS_PATCH_CHECK=1", "HARNESS_DRY_RUN=1"}

func TestGuardRunsTheCommandAfterASuccessfulDryRun(t *testing.T) {
	run := runGuard(t, bothOn, "", "-n", "shop", "scale", "deployment/app", "--replicas=2")
	assert.Equal(t, 0, run.code)
	assert.Equal(t, "ok\n", run.stdout)
	assert.NotContains(t, run.stderr, guardMarker)
	assert.Equal(t, []string{"-n shop scale deployment/app --replicas=2"}, run.calls, "scale is not a dry-run verb")

	run = runGuard(t, bothOn, "kind: ConfigMap\n", "apply", "-f", "-")
	assert.Equal(t, 0, run.code)
	assert.Equal(t, []string{"apply -f - --dry-run=server", "kind: ConfigMap", "apply -f -", "kind: ConfigMap"}, run.calls, "stdin reaches both runs")
}

func TestGuardStopsAFailedDryRun(t *testing.T) {
	run := runGuard(t, append(bothOn, "FAKE_DRY_RUN_FAILS=1"), "", "set", "resources", "deployment/app", "--limits=cpu=-1")
	assert.Equal(t, 1, run.code)
	assert.Contains(t, run.stderr, "Error from server (Invalid)")
	assert.True(t, strings.HasSuffix(run.stderr, guardMarker+dryRunMechanism+"\n"))
	assert.Equal(t, []string{"set resources deployment/app --limits=cpu=-1 --dry-run=server"}, run.calls, "the real command never runs")
}

func TestGuardPassesThroughWhenSwitchedOffOrAlreadyDryRun(t *testing.T) {
	run := runGuard(t, []string{"FAKE_DRY_RUN_FAILS=1"}, "", "apply", "-f", "x.yaml")
	assert.Equal(t, []string{"apply -f x.yaml"}, run.calls)

	run = runGuard(t, append(bothOn, "FAKE_DRY_RUN_FAILS=1"), "", "apply", "-f", "x.yaml", "--dry-run=client")
	assert.Equal(t, []string{"apply -f x.yaml --dry-run=client"}, run.calls)
}

func TestGuardRejectsMalformedPatches(t *testing.T) {
	run := runGuard(t, bothOn, "", "patch", "deployment/app", "--type=json", "-p", `{"op":"replace"}`)
	assert.Equal(t, 1, run.code)
	assert.Contains(t, run.stderr, "must be a list of operations")
	assert.True(t, strings.HasSuffix(run.stderr, guardMarker+patchCheckMechanism+"\n"))
	assert.Equal(t, []string{""}, run.calls, "nothing reaches kubectl")

	run = runGuard(t, append(bothOn, "FAKE_PARSE_FAILS=1"), "", "patch", "deployment/app", "-p", "x: [")
	assert.Equal(t, 1, run.code)
	assert.Contains(t, run.stderr, "unable to parse")
	assert.True(t, strings.HasSuffix(run.stderr, guardMarker+patchCheckMechanism+"\n"))

	run = runGuard(t, bothOn, "", "patch", "deployment/app", "-p", `{"spec":{"replicas":2}}`)
	assert.Equal(t, 0, run.code)
	assert.Equal(t, []string{`patch deployment/app -p {"spec":{"replicas":2}} --dry-run=server`, `patch deployment/app -p {"spec":{"replicas":2}}`}, run.calls)
}
