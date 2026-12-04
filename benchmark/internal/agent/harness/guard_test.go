package harness

import (
	"context"
	"strings"
	"testing"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/harness/kubectlguard"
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

	require.Len(t, inner.specs, 3, "two guarded commands, one passed through")
	assert.Equal(t, "-lc", inner.specs[0].Args[0])
	assert.Equal(t, "export PATH=/opt/harness/bin:$PATH HARNESS_PATCH_CHECK=1 HARNESS_DRY_RUN=1\nkubectl get pods", inner.specs[0].Args[1])
	assert.True(t, strings.HasSuffix(inner.specs[1].Args[1], "\nkubectl apply -f x.yaml"))
	assert.Equal(t, command.Spec{Program: "cat", Args: []string{"--", "x.yaml"}}, inner.specs[2])
}

func TestGuardToolRecordsAndRemovesMarkers(t *testing.T) {
	inner := &recordingShell{result: command.Result{ExitCode: 1, Stderr: "Error from server (Invalid): bad\n" + kubectlguard.Marker + dryRunMechanism + "\n"}}
	tools, err := common.NewSandboxTools(inner, common.Config{MaxTurns: 1, MaxToolCalls: 1})
	require.NoError(t, err)
	recorder := common.NewRecorder(dryRunMechanism)
	tool := guardTool{Tool: tools[0], recorder: recorder}

	result := tool.Execute(context.Background(), bashCall("kubectl apply -f x.yaml"))

	assert.NotContains(t, result.Content, kubectlguard.Marker)
	assert.Contains(t, result.Content, "Error from server (Invalid): bad")
	assert.NotContains(t, result.Details.(common.CommandEvidence).Stderr, kubectlguard.Marker)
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
