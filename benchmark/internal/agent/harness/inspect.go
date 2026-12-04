package harness

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"slices"
	"strings"
	"time"

	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
)

// Mechanism E, inspect (D-048, D-067): a tool that summarises one object of
// any kind with its owners, events and, for a Pod, its node.
const (
	inspectMechanism = "inspect"
	inspectMaxBytes  = 8192
	inspectEvents    = 5
	inspectMaxOwners = 5
)

type inspectTool struct {
	shell    common.Shell
	recorder *common.Recorder
}

func (inspectTool) Definition() inference.Tool {
	return inference.Tool{
		Name:        inspectMechanism,
		Description: "Summarise one Kubernetes object: its status, owner chain up to the top controller, finalizers, deletion timestamp, recent events of the object and its owners, the first unmet condition, and for a Pod its node with taints and conditions.",
		Parameters: json.RawMessage(`{"type":"object","properties":{` +
			`"kind":{"type":"string","description":"Resource kind, for example pod, deployment, node or persistentvolumeclaim"},` +
			`"name":{"type":"string"},` +
			`"namespace":{"type":"string","description":"Leave empty for cluster-scoped objects"}},` +
			`"required":["kind","name"],"additionalProperties":false}`),
	}
}

// inspectedObject is an object of any kind: the common metadata is typed,
// spec and status stay raw and are read per kind.
type inspectedObject struct {
	metav1.TypeMeta   `json:",inline"`
	metav1.ObjectMeta `json:"metadata"`
	Spec              json.RawMessage `json:"spec"`
	Status            json.RawMessage `json:"status"`
}

// conditions are the status conditions of any kind; their common fields are
// those of metav1.Condition.
type conditions struct {
	Conditions []metav1.Condition `json:"conditions"`
}

func (t inspectTool) get(ctx context.Context, kind, name, namespace string) (inspectedObject, error) {
	args := []string{"get", kind, name, "-o", "json"}
	if namespace != "" {
		args = append(args, "-n", namespace)
	}
	output, ok := kubectl(ctx, t.shell, args...)
	if !ok {
		return inspectedObject{}, errors.New(strings.TrimSpace(string(output)))
	}
	var item inspectedObject
	if err := json.Unmarshal(output, &item); err != nil {
		return inspectedObject{}, fmt.Errorf("could not read %s %s: %w", kind, name, err)
	}
	return item, nil
}

func (t inspectTool) Execute(ctx context.Context, call inference.ToolCall) common.ToolResult {
	var arguments struct {
		Kind      string `json:"kind"`
		Name      string `json:"name"`
		Namespace string `json:"namespace"`
	}
	if err := decodeArguments(call, &arguments); err != nil {
		return common.Failed(err, nil)
	}
	if arguments.Kind == "" || arguments.Name == "" {
		return common.Failed(errors.New("inspect needs kind and name"), nil)
	}
	item, err := t.get(ctx, arguments.Kind, arguments.Name, arguments.Namespace)
	if err != nil {
		return common.Failed(err, nil)
	}

	var out strings.Builder
	fmt.Fprintf(&out, "%s %s\n", item.Kind, objectName(item))
	if item.DeletionTimestamp != nil {
		fmt.Fprintf(&out, "Deletion requested at %s\n", item.DeletionTimestamp.UTC().Format(time.RFC3339))
	}
	if len(item.Finalizers) > 0 {
		fmt.Fprintf(&out, "Finalizers: %s\n", strings.Join(item.Finalizers, ", "))
	}
	writeStatus(&out, item)
	if condition := firstUnmetCondition(item.Status); condition != "" {
		fmt.Fprintf(&out, "First unmet condition: %s\n", condition)
	}
	writeEvents(ctx, &out, t.shell, item)

	owner := item
	for range inspectMaxOwners {
		reference := metav1.GetControllerOf(&owner)
		if reference == nil {
			break
		}
		next, err := t.get(ctx, reference.Kind, reference.Name, owner.Namespace)
		if err != nil {
			fmt.Fprintf(&out, "Owner %s %s could not be read: %s\n", reference.Kind, reference.Name, err)
			break
		}
		fmt.Fprintf(&out, "\nOwned by %s %s\n", next.Kind, objectName(next))
		writeStatus(&out, next)
		writeEvents(ctx, &out, t.shell, next)
		owner = next
	}

	if item.Kind == "Pod" {
		t.writeNode(ctx, &out, item)
	}
	text := out.String()
	if len(text) > inspectMaxBytes {
		text = strings.ToValidUTF8(text[:inspectMaxBytes-len(truncatedMarker)], "") + truncatedMarker
	}
	text = strings.TrimRight(text, "\n")
	t.recorder.Fire(ctx, inspectMechanism, text)
	return common.ToolResult{Content: text}
}

func objectName(item inspectedObject) string {
	if item.Namespace == "" {
		return item.Name
	}
	return item.Namespace + "/" + item.Name
}

func writeEvents(ctx context.Context, out *strings.Builder, shell common.Shell, item inspectedObject) {
	events := objectEvents(ctx, shell, item.Kind, item.Name, item.Namespace, inspectEvents)
	if len(events) == 0 {
		return
	}
	out.WriteString("Recent events:\n")
	for _, event := range events {
		fmt.Fprintf(out, "- %s\n", event)
	}
}

// statusCounts are the status fields, across kinds, that summarise an object
// besides its phase.
var statusCounts = []string{"replicas", "updatedReplicas", "readyReplicas", "availableReplicas", "desiredNumberScheduled", "numberReady", "numberAvailable", "succeeded", "failed", "active"}

// writeStatus prints the fields of status that summarise an object: phase,
// replica counts, container states and conditions.
func writeStatus(out *strings.Builder, item inspectedObject) {
	var status map[string]json.RawMessage
	if json.Unmarshal(item.Status, &status) != nil {
		return
	}
	var fields []string
	if phase, ok := status["phase"]; ok {
		fields = append(fields, "phase "+strings.Trim(string(phase), `"`))
	}
	for _, key := range statusCounts {
		if value, ok := status[key]; ok {
			fields = append(fields, key+" "+string(value))
		}
	}
	if len(fields) > 0 {
		fmt.Fprintf(out, "Status: %s\n", strings.Join(fields, ", "))
	}
	if item.Kind == "Pod" {
		var pod corev1.PodStatus
		if json.Unmarshal(item.Status, &pod) == nil {
			writeContainers(out, pod)
		}
	}
	var current conditions
	if json.Unmarshal(item.Status, &current) == nil && len(current.Conditions) > 0 {
		var parts []string
		for _, condition := range current.Conditions {
			parts = append(parts, condition.Type+"="+string(condition.Status))
		}
		fmt.Fprintf(out, "Conditions: %s\n", strings.Join(parts, ", "))
	}
}

func writeContainers(out *strings.Builder, status corev1.PodStatus) {
	for _, container := range append(status.InitContainerStatuses, status.ContainerStatuses...) {
		fmt.Fprintf(out, "Container %s: ready=%t, restarts=%d, %s", container.Name, container.Ready, container.RestartCount, describeState(container.State))
		if terminated := container.LastTerminationState.Terminated; terminated != nil {
			fmt.Fprintf(out, "; last terminated: %s, exit code %d", terminated.Reason, terminated.ExitCode)
		}
		out.WriteString("\n")
	}
}

func describeState(state corev1.ContainerState) string {
	switch {
	case state.Waiting != nil:
		text := "waiting: " + state.Waiting.Reason
		if state.Waiting.Message != "" {
			text += " (" + strings.Join(strings.Fields(state.Waiting.Message), " ") + ")"
		}
		return text
	case state.Terminated != nil:
		return fmt.Sprintf("terminated: %s, exit code %d", state.Terminated.Reason, state.Terminated.ExitCode)
	case state.Running != nil:
		return "running"
	}
	return "no state"
}

// negativeConditions are healthy when False.
var negativeConditions = []string{"MemoryPressure", "DiskPressure", "PIDPressure", "NetworkUnavailable", "ReplicaFailure", "Failed", "Suspended"}

func unmet(condition metav1.Condition) bool {
	if slices.Contains(negativeConditions, condition.Type) {
		return condition.Status == metav1.ConditionTrue
	}
	return condition.Status != metav1.ConditionTrue
}

func describeCondition(condition metav1.Condition) string {
	text := condition.Type + "=" + string(condition.Status)
	if condition.Reason != "" {
		text += " (" + condition.Reason + ")"
	}
	if condition.Message != "" {
		text += ": " + strings.Join(strings.Fields(condition.Message), " ")
	}
	return text
}

func firstUnmetCondition(raw json.RawMessage) string {
	var status conditions
	if json.Unmarshal(raw, &status) != nil {
		return ""
	}
	for _, condition := range status.Conditions {
		if unmet(condition) {
			return describeCondition(condition)
		}
	}
	return ""
}

func (t inspectTool) writeNode(ctx context.Context, out *strings.Builder, pod inspectedObject) {
	var spec corev1.PodSpec
	if json.Unmarshal(pod.Spec, &spec) != nil || spec.NodeName == "" {
		out.WriteString("\nNot scheduled to a node.\n")
		return
	}
	output, ok := kubectl(ctx, t.shell, "get", "node", spec.NodeName, "-o", "json")
	var node corev1.Node
	if !ok || json.Unmarshal(output, &node) != nil {
		fmt.Fprintf(out, "\nNode %s could not be read: %s\n", spec.NodeName, strings.TrimSpace(string(output)))
		return
	}
	fmt.Fprintf(out, "\nNode %s", spec.NodeName)
	if node.Spec.Unschedulable {
		out.WriteString(" (unschedulable)")
	}
	out.WriteString("\n")
	var taints []string
	for _, taint := range node.Spec.Taints {
		text := taint.Key
		if taint.Value != "" {
			text += "=" + taint.Value
		}
		taints = append(taints, text+":"+string(taint.Effect))
	}
	if len(taints) > 0 {
		fmt.Fprintf(out, "Taints: %s\n", strings.Join(taints, ", "))
	} else {
		out.WriteString("Taints: none\n")
	}
	if len(node.Status.Conditions) > 0 {
		var parts []string
		for _, condition := range node.Status.Conditions {
			parts = append(parts, string(condition.Type)+"="+string(condition.Status))
		}
		fmt.Fprintf(out, "Conditions: %s\n", strings.Join(parts, ", "))
	}
}
