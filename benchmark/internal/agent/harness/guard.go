package harness

import (
	"context"
	"path"
	"strings"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/harness/kubectlguard"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/command"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
)

// Mechanisms B and C act on kubectl inside the sandbox: the kubectl-guard
// program (package kubectlguard) is mounted at GuardPath, and the Harness's
// bash commands put its directory first on PATH. Every program the command
// starts, xargs included, then reaches the guard instead of kubectl. Other
// commands, such as the file tools and the check before finishing, reach the
// real kubectl.
const (
	patchCheckMechanism = kubectlguard.PatchSyntaxCheck
	dryRunMechanism     = kubectlguard.ServerDryRun
	// GuardPath is where the sandbox must mount the kubectl-guard program.
	GuardPath = "/opt/harness/bin/kubectl"
)

// guardedShell runs the agent's bash commands with the guard in front of
// kubectl.
type guardedShell struct {
	common.Shell
	patchCheck bool
	dryRun     bool
}

func (s *guardedShell) Exec(ctx context.Context, spec command.Spec) (command.Result, error) {
	if spec.Program != "bash" || len(spec.Args) != 2 || spec.Args[0] != "-lc" {
		return s.Shell.Exec(ctx, spec)
	}
	prefix := "export PATH=" + path.Dir(GuardPath) + ":$PATH"
	if s.patchCheck {
		prefix += " HARNESS_PATCH_CHECK=1"
	}
	if s.dryRun {
		prefix += " HARNESS_DRY_RUN=1"
	}
	guarded := spec
	guarded.Args = []string{"-lc", prefix + "\n" + spec.Args[1]}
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
	if !ok || !strings.Contains(evidence.Stderr, kubectlguard.Marker) {
		return result
	}
	var mechanisms []string
	for line := range strings.SplitSeq(evidence.Stderr, "\n") {
		if mechanism, found := strings.CutPrefix(line, kubectlguard.Marker); found {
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
		if !strings.HasPrefix(line, kubectlguard.Marker) {
			kept = append(kept, line)
		}
	}
	return strings.Join(kept, "\n")
}
