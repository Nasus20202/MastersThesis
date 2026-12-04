package harness

import (
	"context"
	"path"
	"slices"
	"strings"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/harness/kubectlguard"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/command"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
)

// Mechanisms B and C: the bash tool's commands put the kubectl-guard program
// (package kubectlguard), mounted at GuardPath, first on PATH, so every kubectl
// they start reaches the guard.
const (
	patchCheckMechanism = kubectlguard.PatchSyntaxCheck
	dryRunMechanism     = kubectlguard.ServerDryRun
	// GuardPath is where the sandbox must mount the kubectl-guard program.
	GuardPath = "/opt/harness/bin/kubectl"
)

// guardedShell prefixes the script of each command, the last argument of
// `bash -lc`, with the guard's PATH and switches.
type guardedShell struct {
	common.Shell
	patchCheck bool
	dryRun     bool
}

func (s *guardedShell) Exec(ctx context.Context, spec command.Spec) (command.Result, error) {
	prefix := "export PATH=" + path.Dir(GuardPath) + ":$PATH"
	if s.patchCheck {
		prefix += " HARNESS_PATCH_CHECK=1"
	}
	if s.dryRun {
		prefix += " HARNESS_DRY_RUN=1"
	}
	guarded := spec
	guarded.Args = slices.Clone(spec.Args)
	guarded.Args[len(guarded.Args)-1] = prefix + "\n" + spec.Args[len(spec.Args)-1]
	return s.Shell.Exec(ctx, guarded)
}

// guardTool records the guard's firings and removes their markers.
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
