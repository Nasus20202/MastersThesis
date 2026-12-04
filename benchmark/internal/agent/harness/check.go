package harness

import (
	"context"
	"encoding/json"
	"fmt"
	"slices"
	"strings"
	"time"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/command"
)

// Mechanism A, the check before finishing (D-048, D-067): when the model
// stops, the cluster is read with the agent's own kubectl and any unready
// state is listed as facts. It reads only the cluster, never scenario files.
const (
	checkMechanism   = "check_before_finishing"
	checkMaxFirings  = 2
	checkMaxBytes    = 2048
	checkMinAge      = 60 * time.Second
	checkEventWindow = 5 * time.Minute
	checkTimeout     = 30 * time.Second
	checkIntro       = "Before you finish, the cluster shows:\n"
	checkEnding      = "Decide whether these belong to your task; continue if they do."
)

// systemNamespaces are left out of the check: they hold the cluster's own
// components, not workloads.
var systemNamespaces = []string{
	"kube-system", "kube-public", "kube-node-lease", "local-path-storage",
	"calico-system", "calico-apiserver", "tigera-operator",
}

type finishCheck struct {
	shell    common.Shell
	recorder *common.Recorder
	now      func() time.Time
	firings  int
}

// run returns the message for the model, or "" when the check finds nothing
// or has fired its limit.
func (c *finishCheck) run(ctx context.Context) string {
	if c.firings >= checkMaxFirings {
		return ""
	}
	ctx, cancel := context.WithTimeout(ctx, checkTimeout)
	defer cancel()
	observations := c.observe(ctx)
	if len(observations) == 0 {
		return ""
	}
	text := formatCheck(observations)
	c.firings++
	c.recorder.Fire(ctx, checkMechanism, text)
	return text
}

func formatCheck(observations []string) string {
	const moreReserve = len("- and 1000 more\n")
	budget := checkMaxBytes - len(checkIntro) - len(checkEnding)
	var lines strings.Builder
	for index, observation := range observations {
		line := "- " + observation + "\n"
		last := index == len(observations)-1
		if (last && lines.Len()+len(line) > budget) || (!last && lines.Len()+len(line) > budget-moreReserve) {
			fmt.Fprintf(&lines, "- and %d more\n", len(observations)-index)
			break
		}
		lines.WriteString(line)
	}
	return checkIntro + lines.String() + checkEnding
}

type objectList struct {
	Items []object `json:"items"`
}

type object struct {
	Kind     string `json:"kind"`
	Metadata struct {
		Name              string     `json:"name"`
		Namespace         string     `json:"namespace"`
		CreationTimestamp time.Time  `json:"creationTimestamp"`
		DeletionTimestamp *time.Time `json:"deletionTimestamp"`
	} `json:"metadata"`
	Spec   json.RawMessage `json:"spec"`
	Status json.RawMessage `json:"status"`
}

func (o object) key() string { return o.Metadata.Namespace + "/" + o.Metadata.Name }

// observe lists unready state in non-system namespaces. A query that fails is
// skipped: the check reports what it can read and invents nothing.
func (c *finishCheck) observe(ctx context.Context) []string {
	var observations []string
	if items, ok := c.list(ctx, "deployments,statefulsets,daemonsets"); ok {
		for _, item := range items {
			observations = appendIf(observations, controllerObservation(item))
		}
	}
	now := c.now()
	if items, ok := c.list(ctx, "pods"); ok {
		for _, item := range items {
			observations = appendIf(observations, podObservation(item, now))
		}
	}
	if items, ok := c.list(ctx, "jobs"); ok {
		for _, item := range items {
			observations = appendIf(observations, jobObservation(item))
		}
	}
	if items, ok := c.list(ctx, "persistentvolumeclaims"); ok {
		for _, item := range items {
			var status struct {
				Phase string `json:"phase"`
			}
			if json.Unmarshal(item.Status, &status) == nil && status.Phase == "Pending" {
				observations = append(observations, fmt.Sprintf("PersistentVolumeClaim %s is Pending", item.key()))
			}
		}
	}
	observations = append(observations, c.warningEvents(ctx, now)...)
	return observations
}

func appendIf(observations []string, observation string) []string {
	if observation == "" {
		return observations
	}
	return append(observations, observation)
}

func (c *finishCheck) kubectl(ctx context.Context, args ...string) ([]byte, bool) {
	// Through a login shell, like the agent's own bash tool, so the check sees
	// the same environment. The arguments are fixed words.
	result, err := c.shell.Exec(ctx, command.Spec{Program: "bash", Args: []string{"-lc", "kubectl " + strings.Join(args, " ")}})
	if err != nil || result.ExitCode != 0 {
		return nil, false
	}
	return []byte(result.Stdout), true
}

func (c *finishCheck) list(ctx context.Context, resources string) ([]object, bool) {
	output, ok := c.kubectl(ctx, "get", resources, "--all-namespaces", "-o", "json")
	if !ok {
		return nil, false
	}
	var list objectList
	if json.Unmarshal(output, &list) != nil {
		return nil, false
	}
	items := list.Items[:0]
	for _, item := range list.Items {
		if !slices.Contains(systemNamespaces, item.Metadata.Namespace) {
			items = append(items, item)
		}
	}
	return items, true
}

func controllerObservation(item object) string {
	var desired, updated, ready, available int
	switch item.Kind {
	case "Deployment", "StatefulSet":
		var spec struct {
			Replicas *int `json:"replicas"`
		}
		var status struct {
			Updated   int `json:"updatedReplicas"`
			Ready     int `json:"readyReplicas"`
			Available int `json:"availableReplicas"`
		}
		_ = json.Unmarshal(item.Spec, &spec)
		_ = json.Unmarshal(item.Status, &status)
		desired = 1
		if spec.Replicas != nil {
			desired = *spec.Replicas
		}
		updated, ready, available = status.Updated, status.Ready, status.Available
	case "DaemonSet":
		var status struct {
			Desired   int `json:"desiredNumberScheduled"`
			Updated   int `json:"updatedNumberScheduled"`
			Ready     int `json:"numberReady"`
			Available int `json:"numberAvailable"`
		}
		_ = json.Unmarshal(item.Status, &status)
		desired, updated, ready, available = status.Desired, status.Updated, status.Ready, status.Available
	default:
		return ""
	}
	if updated >= desired && ready >= desired && available >= desired {
		return ""
	}
	return fmt.Sprintf("%s %s: %d requested, %d updated, %d ready, %d available", item.Kind, item.key(), desired, updated, ready, available)
}

type podStatus struct {
	Phase      string `json:"phase"`
	Conditions []struct {
		Type               string    `json:"type"`
		Status             string    `json:"status"`
		LastTransitionTime time.Time `json:"lastTransitionTime"`
	} `json:"conditions"`
	ContainerStatuses []struct {
		Name  string `json:"name"`
		State struct {
			Waiting *struct {
				Reason string `json:"reason"`
			} `json:"waiting"`
		} `json:"state"`
	} `json:"containerStatuses"`
}

func podObservation(item object, now time.Time) string {
	name := "Pod " + item.key()
	if deleted := item.Metadata.DeletionTimestamp; deleted != nil {
		if now.Sub(*deleted) > checkMinAge {
			return fmt.Sprintf("%s has been Terminating for %ds", name, int(now.Sub(*deleted).Seconds()))
		}
		return ""
	}
	var status podStatus
	if json.Unmarshal(item.Status, &status) != nil || status.Phase == "Succeeded" || status.Phase == "Failed" {
		return ""
	}
	for _, container := range status.ContainerStatuses {
		if waiting := container.State.Waiting; waiting != nil && waiting.Reason == "CrashLoopBackOff" {
			return fmt.Sprintf("%s: container %s is in CrashLoopBackOff", name, container.Name)
		}
	}
	if status.Phase == "Pending" {
		if age := now.Sub(item.Metadata.CreationTimestamp); age > checkMinAge {
			return fmt.Sprintf("%s has been Pending for %ds", name, int(age.Seconds()))
		}
		return ""
	}
	for _, condition := range status.Conditions {
		if condition.Type == "Ready" && condition.Status != "True" {
			if age := now.Sub(condition.LastTransitionTime); age > checkMinAge {
				return fmt.Sprintf("%s has not been Ready for %ds", name, int(age.Seconds()))
			}
		}
	}
	return ""
}

func jobObservation(item object) string {
	var status struct {
		Conditions []struct {
			Type   string `json:"type"`
			Status string `json:"status"`
			Reason string `json:"reason"`
		} `json:"conditions"`
	}
	if json.Unmarshal(item.Status, &status) != nil {
		return ""
	}
	for _, condition := range status.Conditions {
		if condition.Type == "Failed" && condition.Status == "True" {
			return fmt.Sprintf("Job %s failed (%s)", item.key(), condition.Reason)
		}
	}
	return ""
}

type eventList struct {
	Items []struct {
		Metadata struct {
			Namespace string `json:"namespace"`
		} `json:"metadata"`
		InvolvedObject struct {
			Kind string `json:"kind"`
			Name string `json:"name"`
		} `json:"involvedObject"`
		Reason        string     `json:"reason"`
		Message       string     `json:"message"`
		LastTimestamp *time.Time `json:"lastTimestamp"`
		EventTime     *time.Time `json:"eventTime"`
		Series        *struct {
			LastObservedTime *time.Time `json:"lastObservedTime"`
		} `json:"series"`
	} `json:"items"`
}

const eventMessageBytes = 160

// warningEvents lists Warning events of the last 5 minutes whose object still
// exists, one per object and reason. Events outlive their objects, so without
// the existence check the Pods of a replaced ReplicaSet are reported after the
// fix is done.
func (c *finishCheck) warningEvents(ctx context.Context, now time.Time) []string {
	output, ok := c.kubectl(ctx, "get", "events", "--all-namespaces", "--field-selector", "type=Warning", "-o", "json")
	if !ok {
		return nil
	}
	var events eventList
	if json.Unmarshal(output, &events) != nil {
		return nil
	}
	seen := map[string]bool{}
	exists := map[string]bool{}
	var observations []string
	for _, event := range events.Items {
		if slices.Contains(systemNamespaces, event.Metadata.Namespace) {
			continue
		}
		var last *time.Time
		switch {
		case event.Series != nil && event.Series.LastObservedTime != nil:
			last = event.Series.LastObservedTime
		case event.LastTimestamp != nil:
			last = event.LastTimestamp
		default:
			last = event.EventTime
		}
		if last == nil || now.Sub(*last) > checkEventWindow {
			continue
		}
		key := event.Metadata.Namespace + "/" + event.InvolvedObject.Kind + "/" + event.InvolvedObject.Name + "/" + event.Reason
		if seen[key] {
			continue
		}
		seen[key] = true
		object := event.Metadata.Namespace + "/" + event.InvolvedObject.Kind + "/" + event.InvolvedObject.Name
		if _, checked := exists[object]; !checked {
			exists[object] = c.exists(ctx, event.InvolvedObject.Kind, event.InvolvedObject.Name, event.Metadata.Namespace)
		}
		if !exists[object] {
			continue
		}
		message := strings.Join(strings.Fields(event.Message), " ")
		if len(message) > eventMessageBytes {
			message = strings.ToValidUTF8(message[:eventMessageBytes], "") + "…"
		}
		observations = append(observations, fmt.Sprintf("Warning event on %s %s/%s: %s: %s",
			event.InvolvedObject.Kind, event.Metadata.Namespace, event.InvolvedObject.Name, event.Reason, message))
	}
	return observations
}

// exists reports whether an object can still be read. Only a NotFound answer
// counts as gone: an object the check cannot read is kept.
func (c *finishCheck) exists(ctx context.Context, kind, name, namespace string) bool {
	result, err := c.shell.Exec(ctx, command.Spec{Program: "bash", Args: []string{"-lc", "kubectl get " + kind + " " + name + " -n " + namespace + " -o name"}})
	if err != nil || result.ExitCode == 0 {
		return true
	}
	return !strings.Contains(result.Stderr, "NotFound")
}
