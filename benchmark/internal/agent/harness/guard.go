package harness

import (
	"context"
	_ "embed"
	"fmt"
	"strings"
	"sync"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/command"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
)

// Mechanisms B and C act on kubectl inside the sandbox through
// kubectl-guard.py (see its header).
const (
	patchCheckMechanism = "patch_syntax_check"
	dryRunMechanism     = "server_dry_run"
	guardPath           = "/tmp/harness/kubectl-guard.py"
	guardMarker         = "##harness-fired:"
	guardContentEnv     = "HARNESS_GUARD_SCRIPT"
	guardInstallScript  = `mkdir -p "$(dirname "$1")" && printf '%s' "$` + guardContentEnv + `" > "$1"`
	// The sandbox mounts /tmp noexec under a read-only root, so the guard is
	// a bash function run through python3 rather than an executable in PATH.
	// Exported, it also covers subshells and bash -c; programs that start
	// kubectl themselves, such as xargs, reach the real one.
	guardFunction = `kubectl() { python3 -I ` + guardPath + ` "$@"; }; export -f kubectl`
)

//go:embed kubectl-guard.py
var guardScript string

// guardedShell runs the agent's bash commands with kubectl as the guard.
// Other commands, such as the file tools and the check before finishing,
// reach the real kubectl.
type guardedShell struct {
	common.Shell
	patchCheck bool
	dryRun     bool
	install    sync.Once
	installErr error
}

func (s *guardedShell) Exec(ctx context.Context, spec command.Spec) (command.Result, error) {
	if spec.Program != "bash" || len(spec.Args) != 2 || spec.Args[0] != "-lc" {
		return s.Shell.Exec(ctx, spec)
	}
	s.install.Do(func() {
		result, err := s.Shell.Exec(ctx, command.Spec{
			Program: "bash",
			Args:    []string{"-c", guardInstallScript, "install", guardPath},
			Env:     map[string]string{guardContentEnv: guardScript},
		})
		if err != nil {
			s.installErr = fmt.Errorf("install harness kubectl guard: %w: %s", err, strings.TrimSpace(result.Stderr))
		}
	})
	if s.installErr != nil {
		return command.Result{}, s.installErr
	}
	var prefix strings.Builder
	prefix.WriteString(guardFunction)
	if s.patchCheck {
		prefix.WriteString("; export HARNESS_PATCH_CHECK=1")
	}
	if s.dryRun {
		prefix.WriteString("; export HARNESS_DRY_RUN=1")
	}
	guarded := spec
	guarded.Args = []string{"-lc", prefix.String() + "\n" + spec.Args[1]}
	return s.Shell.Exec(ctx, guarded)
}

// guardTool records the guard's firings from the bash result and removes the
// marker lines before the model sees it.
type guardTool struct {
	common.Tool
	recorder *common.Recorder
}

func (t guardTool) Execute(ctx context.Context, call inference.ToolCall) common.ToolResult {
	result := t.Tool.Execute(ctx, call)
	evidence, ok := result.Details.(common.CommandEvidence)
	if !ok || !strings.Contains(evidence.Stderr, guardMarker) {
		return result
	}
	var mechanisms []string
	for line := range strings.SplitSeq(evidence.Stderr, "\n") {
		if mechanism, found := strings.CutPrefix(line, guardMarker); found {
			mechanisms = append(mechanisms, strings.TrimSpace(mechanism))
		}
	}
	result.Content = stripMarkers(result.Content)
	evidence.Stderr = stripMarkers(evidence.Stderr)
	result.Details = evidence
	for _, mechanism := range mechanisms {
		t.recorder.Fire(ctx, mechanism, result.Content)
	}
	return result
}

func stripMarkers(content string) string {
	lines := strings.Split(content, "\n")
	kept := lines[:0]
	for _, line := range lines {
		if !strings.HasPrefix(line, guardMarker) {
			kept = append(kept, line)
		}
	}
	return strings.Join(kept, "\n")
}
