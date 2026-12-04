package harness

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"slices"
	"sort"
	"strings"
	"time"

	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
)

// Mechanism D, rollout_wait (D-048, D-067): a tool that waits for a
// controller's rollout and reports its counts and, when it does not complete,
// why its Pods are not ready.
const (
	rolloutMechanism      = "rollout_wait"
	rolloutDefaultTimeout = 45
	rolloutMaxTimeout     = 50
	rolloutPollInterval   = 2 * time.Second
)

var rolloutKinds = []string{"deployment", "statefulset", "daemonset"}

type rolloutTool struct {
	shell    common.Shell
	recorder *common.Recorder
	now      func() time.Time
	sleep    func(context.Context, time.Duration) error
}

func (rolloutTool) Definition() inference.Tool {
	return inference.Tool{
		Name:        rolloutMechanism,
		Description: "Wait until a Deployment, StatefulSet or DaemonSet has finished rolling out, or the timeout passes. Returns whether the rollout completed, its requested, updated, ready and available counts, and for an incomplete rollout the state and last event of each Pod that is not ready.",
		Parameters: json.RawMessage(`{"type":"object","properties":{` +
			`"kind":{"type":"string","enum":["deployment","statefulset","daemonset"]},` +
			`"name":{"type":"string"},` +
			`"namespace":{"type":"string"},` +
			`"timeout_seconds":{"type":"integer","minimum":1,"maximum":50,"description":"How long to wait; 45 by default"}},` +
			`"required":["kind","name","namespace"],"additionalProperties":false}`),
	}
}

type rolloutArguments struct {
	Kind           string `json:"kind"`
	Name           string `json:"name"`
	Namespace      string `json:"namespace"`
	TimeoutSeconds int    `json:"timeout_seconds"`
}

func (t rolloutTool) Execute(ctx context.Context, call inference.ToolCall) common.ToolResult {
	var arguments rolloutArguments
	if err := decodeArguments(call, &arguments); err != nil {
		return common.Failed(err, nil)
	}
	arguments.Kind = strings.ToLower(arguments.Kind)
	if !slices.Contains(rolloutKinds, arguments.Kind) || arguments.Name == "" || arguments.Namespace == "" {
		return common.Failed(errors.New("rollout_wait needs kind (deployment, statefulset or daemonset), name and namespace"), nil)
	}
	timeout := arguments.TimeoutSeconds
	if timeout <= 0 {
		timeout = rolloutDefaultTimeout
	}
	timeout = min(timeout, rolloutMaxTimeout)

	// The deadline counts the kubectl calls too, so the tool stays within
	// the 60 s tool deadline.
	deadline := t.now().Add(time.Duration(timeout) * time.Second)
	var state rolloutState
	for {
		output, ok := kubectl(ctx, t.shell, "get", arguments.Kind, arguments.Name, "-n", arguments.Namespace, "-o", "json")
		if !ok {
			return common.Failed(errors.New(strings.TrimSpace(string(output))), nil)
		}
		var err error
		if state, err = newRolloutState(arguments.Kind, output); err != nil {
			return common.Failed(fmt.Errorf("could not read %s: %w", arguments.Kind, err), nil)
		}
		if state.complete() || t.now().Add(rolloutPollInterval).After(deadline) {
			break
		}
		if err := t.sleep(ctx, rolloutPollInterval); err != nil {
			break
		}
	}
	text := state.format(arguments, timeout)
	if !state.complete() {
		text += t.unreadyPods(ctx, arguments.Namespace, state.selector)
	}
	t.recorder.Fire(ctx, rolloutMechanism, text)
	return common.ToolResult{Content: text}
}

type rolloutState struct {
	desired, updated, ready, available int32
	observed                           bool
	selector                           map[string]string
}

// newRolloutState reads the counts of one controller; kind is one of
// rolloutKinds.
func newRolloutState(kind string, output []byte) (rolloutState, error) {
	var state rolloutState
	switch kind {
	case "deployment":
		var item appsv1.Deployment
		if err := json.Unmarshal(output, &item); err != nil {
			return state, err
		}
		state = replicaState(item.ObjectMeta, item.Spec.Replicas, item.Spec.Selector, item.Status.ObservedGeneration,
			item.Status.Replicas, item.Status.UpdatedReplicas, item.Status.ReadyReplicas, item.Status.AvailableReplicas)
	case "statefulset":
		var item appsv1.StatefulSet
		if err := json.Unmarshal(output, &item); err != nil {
			return state, err
		}
		state = replicaState(item.ObjectMeta, item.Spec.Replicas, item.Spec.Selector, item.Status.ObservedGeneration,
			item.Status.Replicas, item.Status.UpdatedReplicas, item.Status.ReadyReplicas, item.Status.AvailableReplicas)
	default:
		var item appsv1.DaemonSet
		if err := json.Unmarshal(output, &item); err != nil {
			return state, err
		}
		state = rolloutState{
			desired: item.Status.DesiredNumberScheduled, updated: item.Status.UpdatedNumberScheduled,
			ready: item.Status.NumberReady, available: item.Status.NumberAvailable,
			observed: item.Status.ObservedGeneration >= item.Generation, selector: matchLabels(item.Spec.Selector),
		}
	}
	return state, nil
}

func replicaState(meta metav1.ObjectMeta, requested *int32, selector *metav1.LabelSelector, observedGeneration int64, current, updated, ready, available int32) rolloutState {
	state := rolloutState{
		desired: replicas(requested), updated: updated, ready: ready, available: available,
		observed: observedGeneration >= meta.Generation, selector: matchLabels(selector),
	}
	// Old Pods still running mean the rollout is not over.
	if current > updated {
		state.observed = false
	}
	return state
}

func matchLabels(selector *metav1.LabelSelector) map[string]string {
	if selector == nil {
		return nil
	}
	return selector.MatchLabels
}

func (s rolloutState) complete() bool {
	return s.observed && s.updated >= s.desired && s.ready >= s.desired && s.available >= s.desired
}

func (s rolloutState) format(arguments rolloutArguments, timeout int) string {
	verdict := "completed"
	if !s.complete() {
		verdict = fmt.Sprintf("did not complete within %ds", timeout)
	}
	return fmt.Sprintf("Rollout of %s %s/%s %s: %d requested, %d updated, %d ready, %d available.",
		arguments.Kind, arguments.Namespace, arguments.Name, verdict, s.desired, s.updated, s.ready, s.available)
}

// unreadyPods lists the state and last event of each selected Pod that is
// not ready.
func (t rolloutTool) unreadyPods(ctx context.Context, namespace string, selector map[string]string) string {
	if len(selector) == 0 {
		return ""
	}
	var labels []string
	for key, value := range selector {
		labels = append(labels, key+"="+value)
	}
	sort.Strings(labels)
	output, ok := kubectl(ctx, t.shell, "get", "pods", "-n", namespace, "-l", strings.Join(labels, ","), "-o", "json")
	if !ok {
		return ""
	}
	var pods corev1.PodList
	if json.Unmarshal(output, &pods) != nil {
		return ""
	}
	var lines strings.Builder
	for _, pod := range pods.Items {
		if podReady(pod.Status) {
			continue
		}
		fmt.Fprintf(&lines, "\n- Pod %s: %s", pod.Name, podState(pod.Status))
		if events := objectEvents(ctx, t.shell, "Pod", pod.Name, namespace, 1); len(events) > 0 {
			fmt.Fprintf(&lines, "; last event: %s", events[0])
		}
	}
	if lines.Len() == 0 {
		return ""
	}
	return "\nPods not ready:" + lines.String()
}

func podReady(status corev1.PodStatus) bool {
	for _, condition := range status.Conditions {
		if condition.Type == corev1.PodReady {
			return condition.Status == corev1.ConditionTrue
		}
	}
	return false
}

// podState is the phase and, for each container that is not running, why.
func podState(status corev1.PodStatus) string {
	parts := []string{string(status.Phase)}
	for _, container := range status.ContainerStatuses {
		if waiting := container.State.Waiting; waiting != nil {
			parts = append(parts, fmt.Sprintf("container %s waiting (%s)", container.Name, waiting.Reason))
		}
	}
	return strings.Join(parts, ", ")
}
