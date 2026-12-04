package results

import (
	"context"
	"os/exec"
	"strings"
	"time"
)

func NewRunID(startedAt time.Time) string {
	timestamp := startedAt.UTC().Format("2006-01-02-15-04-05.000Z")
	return "run-" + strings.Replace(timestamp, ".", "-", 1)
}

func RepositoryProvenance(ctx context.Context, dir string) (string, bool) {
	rootOutput, err := exec.CommandContext(ctx, "git", "-C", dir, "rev-parse", "--show-toplevel").Output()
	if err != nil {
		return "", false
	}
	root := strings.TrimSpace(string(rootOutput))
	if root == "" {
		return "", false
	}
	revisionOutput, err := exec.CommandContext(ctx, "git", "-C", root, "rev-parse", "HEAD").Output()
	if err != nil {
		return "", false
	}
	statusOutput, err := exec.CommandContext(ctx, "git", "-C", root, "status", "--porcelain").Output()
	if err != nil {
		return strings.TrimSpace(string(revisionOutput)), false
	}
	return strings.TrimSpace(string(revisionOutput)), strings.TrimSpace(string(statusOutput)) != ""
}
