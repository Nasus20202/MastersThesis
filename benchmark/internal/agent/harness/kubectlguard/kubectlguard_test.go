package kubectlguard

import (
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"
)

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

func runGuard(t *testing.T, guard Guard, env []string, stdin string, args ...string) guardRun {
	t.Helper()
	dir := t.TempDir()
	guard.Kubectl = filepath.Join(dir, "kubectl")
	require.NoError(t, os.WriteFile(guard.Kubectl, []byte(fakeKubectl), 0o755))
	log := filepath.Join(dir, "log")
	t.Setenv("FAKE_LOG", log)
	t.Setenv("FAKE_DRY_RUN_FAILS", "")
	t.Setenv("FAKE_PARSE_FAILS", "")
	for _, variable := range env {
		name, value, _ := strings.Cut(variable, "=")
		t.Setenv(name, value)
	}
	var input []byte
	if ReadsStdin(args) {
		input = []byte(stdin)
	}
	var stdout, stderr strings.Builder
	code := guard.Run(t.Context(), args, input, &stdout, &stderr)
	logged, _ := os.ReadFile(log)
	return guardRun{stdout: stdout.String(), stderr: stderr.String(), code: code, calls: strings.Split(strings.TrimSpace(string(logged)), "\n")}
}

var bothOn = Guard{PatchCheck: true, DryRun: true}

func TestVerbSkipsGlobalFlags(t *testing.T) {
	verb, rest := Verb([]string{"-n", "create", "--context=x", "get", "pods"})
	assert.Equal(t, "get", verb, "a namespace named like a verb is a flag value")
	assert.Equal(t, []string{"pods"}, rest)
}

func TestGuardRunsTheCommandAfterASuccessfulDryRun(t *testing.T) {
	run := runGuard(t, bothOn, nil, "", "-n", "shop", "set", "image", "deployment/app", "app=nginx:1")
	assert.Equal(t, 0, run.code)
	assert.Equal(t, "ok\n", run.stdout, "only the real run's output is shown")
	assert.NotContains(t, run.stderr, Marker)
	assert.Equal(t, []string{"-n shop set image deployment/app app=nginx:1 --dry-run=server", "-n shop set image deployment/app app=nginx:1"}, run.calls)

	run = runGuard(t, bothOn, nil, "kind: ConfigMap\n", "apply", "-f", "-")
	assert.Equal(t, 0, run.code)
	assert.Equal(t, []string{"apply -f - --dry-run=server", "kind: ConfigMap", "apply -f -", "kind: ConfigMap"}, run.calls, "stdin reaches both runs")
}

func TestGuardStopsAFailedDryRun(t *testing.T) {
	run := runGuard(t, bothOn, []string{"FAKE_DRY_RUN_FAILS=1"}, "", "set", "resources", "deployment/app", "--limits=cpu=-1")
	assert.Equal(t, 1, run.code)
	assert.Contains(t, run.stderr, "Error from server (Invalid)")
	assert.True(t, strings.HasSuffix(run.stderr, Marker+ServerDryRun+"\n"))
	assert.Equal(t, []string{"set resources deployment/app --limits=cpu=-1 --dry-run=server"}, run.calls, "the real command never runs")
}

func TestGuardPassesThroughWhenSwitchedOffOrAlreadyDryRun(t *testing.T) {
	run := runGuard(t, Guard{}, []string{"FAKE_DRY_RUN_FAILS=1"}, "", "apply", "-f", "x.yaml")
	assert.Equal(t, []string{"apply -f x.yaml"}, run.calls)

	run = runGuard(t, bothOn, []string{"FAKE_DRY_RUN_FAILS=1"}, "", "apply", "-f", "x.yaml", "--dry-run=client")
	assert.Equal(t, []string{"apply -f x.yaml --dry-run=client"}, run.calls)
}

func TestGuardRejectsMalformedPatches(t *testing.T) {
	run := runGuard(t, bothOn, nil, "", "patch", "deployment/app", "--type=json", "-p", `{"op":"replace"}`)
	assert.Equal(t, 1, run.code)
	assert.Contains(t, run.stderr, "must be a list of operations")
	assert.True(t, strings.HasSuffix(run.stderr, Marker+PatchSyntaxCheck+"\n"))
	assert.Equal(t, []string{""}, run.calls, "nothing reaches kubectl")

	run = runGuard(t, bothOn, []string{"FAKE_PARSE_FAILS=1"}, "", "patch", "deployment/app", "-p", "x: [")
	assert.Equal(t, 1, run.code)
	assert.Contains(t, run.stderr, "unable to parse")
	assert.True(t, strings.HasSuffix(run.stderr, Marker+PatchSyntaxCheck+"\n"))

	run = runGuard(t, bothOn, nil, "", "patch", "deployment/app", "-p", `{"spec":{"replicas":2}}`)
	assert.Equal(t, 0, run.code)
	assert.Equal(t, []string{`patch deployment/app -p {"spec":{"replicas":2}} --dry-run=server`, `patch deployment/app -p {"spec":{"replicas":2}}`}, run.calls)
}

func TestGuardsOnlyWriteVerbs(t *testing.T) {
	assert.True(t, Guards("apply"))
	assert.False(t, Guards("get"))
	assert.False(t, Guards("delete"), "delete has no body to check and is not dry-run first")
}
