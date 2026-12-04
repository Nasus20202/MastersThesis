package common

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"strings"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/command"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
)

// Tool names that the Harness and the analysis look up.
const (
	BashToolName   = "bash"
	SearchToolName = "search_docs" // the RAG condition's search tool
)

const truncatedCommandOutputMarker = "\n[command output truncated; full stdout/stderr is preserved in evidence]\n"

// bashTool bounds one shell result placed in the model conversation to
// maxOutputBytes. The complete stdout and stderr remain in CommandEvidence for
// reproducibility and later inspection.
type bashTool struct {
	shell          Shell
	maxOutputBytes int
}

func NewBashTool(shell Shell, maxOutputBytes int) (Tool, error) {
	if shell == nil {
		return nil, errors.New("bash shell is required")
	}
	if maxOutputBytes < 1 {
		return nil, errors.New("bash maximum output bytes must be at least 1")
	}
	return bashTool{shell: shell, maxOutputBytes: maxOutputBytes}, nil
}

func BashTool() inference.Tool {
	return inference.Tool{
		Name:        BashToolName,
		Description: "Execute a shell command inside the isolated benchmark sandbox.",
		Parameters:  json.RawMessage(`{"type":"object","properties":{"command":{"type":"string","description":"Shell command to execute"}},"required":["command"],"additionalProperties":false}`),
	}
}

func (bashTool) Definition() inference.Tool { return BashTool() }

// CommandEvidence preserves raw shell evidence separately from the model-
// visible formatted output.
type CommandEvidence struct {
	Command         string  `json:"command,omitempty"`
	Stdout          string  `json:"stdout"`
	Stderr          string  `json:"stderr"`
	ExitCode        int     `json:"exit_code"`
	DurationSeconds float64 `json:"duration_seconds"`
}

func (t bashTool) Execute(ctx context.Context, call inference.ToolCall) ToolResult {
	var arguments struct {
		Command string `json:"command"`
	}
	if err := json.Unmarshal([]byte(call.Arguments), &arguments); err != nil {
		return Failed(fmt.Errorf("malformed bash arguments: %w", err), nil)
	}
	if strings.TrimSpace(arguments.Command) == "" {
		return Failed(errors.New("bash command is required"), nil)
	}

	commandResult, execErr := t.shell.Exec(ctx, command.Spec{
		Program: "bash",
		Args:    []string{"-lc", arguments.Command},
	})
	details := CommandEvidence{
		Command:         arguments.Command,
		Stdout:          commandResult.Stdout,
		Stderr:          commandResult.Stderr,
		ExitCode:        commandResult.ExitCode,
		DurationSeconds: commandResult.Duration.Seconds(),
	}
	return ToolResult{
		Content: formatCommandResult(commandResult, execErr, t.maxOutputBytes),
		Details: details,
		Error:   execErr,
	}
}

func formatCommandResult(result command.Result, execErr error, maxOutputBytes int) string {
	var builder strings.Builder
	fmt.Fprintf(&builder, "exit_code: %d\n", result.ExitCode)
	builder.WriteString("stdout:\n")
	builder.WriteString(result.Stdout)
	if !strings.HasSuffix(result.Stdout, "\n") {
		builder.WriteByte('\n')
	}
	builder.WriteString("stderr:\n")
	builder.WriteString(result.Stderr)
	if !strings.HasSuffix(result.Stderr, "\n") {
		builder.WriteByte('\n')
	}
	// A nonzero command exit already appears above. The sandbox wraps it as an
	// execution error, but showing that wrapper suggests the tool itself failed.
	if execErr != nil && result.ExitCode <= 0 {
		fmt.Fprintf(&builder, "error: %s\n", execErr)
	}
	return limitOutput(builder.String(), truncatedCommandOutputMarker, maxOutputBytes)
}

// limitOutput keeps the head and tail of content within maxBytes, joined by
// marker. A cap too small for the marker keeps only the head.
func limitOutput(content, marker string, maxBytes int) string {
	if len(content) <= maxBytes {
		return content
	}
	if maxBytes <= len(marker) {
		return content[:maxBytes]
	}
	available := maxBytes - len(marker)
	head := available / 2
	tail := available - head
	return content[:head] + marker + content[len(content)-tail:]
}
