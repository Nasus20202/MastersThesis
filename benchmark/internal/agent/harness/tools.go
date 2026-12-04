package harness

import (
	"context"
	"encoding/json"
	"fmt"
	"sort"
	"strings"
	"time"

	corev1 "k8s.io/api/core/v1"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
)

// Mechanisms D and E (D-048, D-067) are two read-only tools that the model
// calls itself: rollout_wait (rollout.go) and inspect (inspect.go). They read
// the cluster with the agent's own kubectl. This file holds what both use.

const truncatedMarker = "\n[output truncated]"

func decodeArguments(call inference.ToolCall, target any) error {
	if err := json.Unmarshal([]byte(call.Arguments), target); err != nil {
		return fmt.Errorf("malformed %s arguments: %w", call.Name, err)
	}
	return nil
}

// objectEvents returns the newest events of one object, newest first.
func objectEvents(ctx context.Context, shell common.Shell, kind, name, namespace string, limit int) []string {
	args := []string{"get", "events", "--field-selector", "involvedObject.kind=" + kind + ",involvedObject.name=" + name, "-o", "json"}
	if namespace == "" {
		args = append(args, "--all-namespaces")
	} else {
		args = append(args, "-n", namespace)
	}
	output, ok := kubectl(ctx, shell, args...)
	if !ok {
		return nil
	}
	var events corev1.EventList
	if json.Unmarshal(output, &events) != nil {
		return nil
	}
	sort.SliceStable(events.Items, func(i, j int) bool { return lastSeen(events.Items[i]).After(lastSeen(events.Items[j])) })
	var lines []string
	for _, event := range events.Items[:min(limit, len(events.Items))] {
		count := event.Count
		if event.Series != nil && event.Series.Count > count {
			count = event.Series.Count
		}
		line := fmt.Sprintf("%s %s: %s", event.Type, event.Reason, strings.Join(strings.Fields(event.Message), " "))
		if count > 1 {
			line += fmt.Sprintf(" (x%d)", count)
		}
		lines = append(lines, line)
	}
	return lines
}

func sleepContext(ctx context.Context, duration time.Duration) error {
	timer := time.NewTimer(duration)
	defer timer.Stop()
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-timer.C:
		return nil
	}
}
