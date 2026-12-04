package harness

import (
	"context"
	"strings"
	"testing"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/command"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"
)

// answer is one scripted kubectl reply: the first answer whose prefix starts
// the kubectl arguments is used, and with several outputs they are given in
// turn, the last one repeated.
type answer struct {
	prefix  string
	outputs []string
}

type scriptedShell struct {
	answers []*answer
	calls   []string
}

func (s *scriptedShell) Exec(_ context.Context, spec command.Spec) (command.Result, error) {
	line := strings.Join(spec.Args[3:], " ")
	s.calls = append(s.calls, line)
	for _, answer := range s.answers {
		if strings.HasPrefix(line, answer.prefix) {
			output := answer.outputs[0]
			if len(answer.outputs) > 1 {
				answer.outputs = answer.outputs[1:]
			}
			return command.Result{Stdout: output}, nil
		}
	}
	return command.Result{ExitCode: 1, Stderr: `Error from server (NotFound): not found`}, nil
}

func call(name, arguments string) inference.ToolCall {
	return inference.ToolCall{ID: "call", Type: "function", Name: name, Arguments: arguments}
}

func TestKubectlPassesModelArgumentsAsParameters(t *testing.T) {
	shell := &recordingShell{}
	kubectl(context.Background(), shell, "get", "pod", "$(rm -rf /)")
	require.Len(t, shell.specs, 1)
	assert.Equal(t, []string{"-lc", `kubectl "$@"`, "kubectl", "get", "pod", "$(rm -rf /)"}, shell.specs[0].Args)
}
