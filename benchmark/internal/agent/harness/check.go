package harness

import (
	"context"
	"encoding/json"
	"fmt"
	"slices"
	"strings"
	"time"

	appsv1 "k8s.io/api/apps/v1"
	batchv1 "k8s.io/api/batch/v1"
	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/command"
)

// Mechanism A, the check before finishing (D-048, D-067): when the model
// stops, the cluster is read with the agent's own kubectl and any unready
// state is listed as facts. It reads only the cluster, never scenario files.
// Its limits come from the config (CheckLimits).
const (
	checkMechanism    = "check_before_finishing"
	checkIntro        = "Before you finish, the cluster shows:\n"
	checkEnding       = "Decide whether these belong to your task; continue if they do."
	checkMoreFormat   = "- and %d more\n"
	eventMessageBytes = 160
)

// systemNamespaces hold the cluster's own components. The check reads every
// namespace, but leaves out their Warning events: the cluster's boot leaves
// some there in the first minutes of every attempt.
var systemNamespaces = []string{
	"kube-system", "kube-public", "kube-node-lease", "local-path-storage",
	"calico-system", "calico-apiserver", "tigera-operator",
}

// CheckLimits bound the check before finishing.
type CheckLimits struct {
	MaxFirings  int           // per attempt
	MaxBytes    int           // of one message
	MinAge      time.Duration // before a Pending or unready Pod is reported
	EventWindow time.Duration // how far back Warning events are read
	Timeout     time.Duration // for all queries of one check
}

type finishCheck struct {
	shell    common.Shell
	recorder *common.Recorder
	limits   CheckLimits
	now      func() time.Time
	firings  int
}

// run returns the message for the model, or "" when the check finds nothing
// or has fired its limit.
func (c *finishCheck) run(ctx context.Context) string {
	if c.firings >= c.limits.MaxFirings {
		return ""
	}
	ctx, cancel := context.WithTimeout(ctx, c.limits.Timeout)
	defer cancel()
	observations := c.observe(ctx)
	if len(observations) == 0 {
		return ""
	}
	text := formatCheck(observations, c.limits.MaxBytes)
	c.firings++
	c.recorder.Fire(ctx, checkMechanism, text)
	return text
}

// formatCheck lists the observations within maxBytes, ending with how many
// did not fit.
func formatCheck(observations []string, maxBytes int) string {
	moreReserve := len(fmt.Sprintf(checkMoreFormat, len(observations)))
	budget := maxBytes - len(checkIntro) - len(checkEnding)
	var lines strings.Builder
	for index, observation := range observations {
		line := "- " + observation + "\n"
		reserve := moreReserve
		if index == len(observations)-1 {
			reserve = 0
		}
		if lines.Len()+len(line) > budget-reserve {
			fmt.Fprintf(&lines, checkMoreFormat, len(observations)-index)
			break
		}
		lines.WriteString(line)
	}
	return checkIntro + lines.String() + checkEnding
}

// observe lists unready state in all namespaces. A query that fails is
// skipped: the check reports what it can read and invents nothing.
func (c *finishCheck) observe(ctx context.Context) []string {
	var observations []string
	var deployments appsv1.DeploymentList
	if c.list(ctx, "deployments", &deployments) {
		for _, item := range deployments.Items {
			observations = appendIf(observations, rolloutObservation("Deployment", item.ObjectMeta,
				replicas(item.Spec.Replicas), item.Status.UpdatedReplicas, item.Status.ReadyReplicas, item.Status.AvailableReplicas))
		}
	}
	var statefulSets appsv1.StatefulSetList
	if c.list(ctx, "statefulsets", &statefulSets) {
		for _, item := range statefulSets.Items {
			observations = appendIf(observations, rolloutObservation("StatefulSet", item.ObjectMeta,
				replicas(item.Spec.Replicas), item.Status.UpdatedReplicas, item.Status.ReadyReplicas, item.Status.AvailableReplicas))
		}
	}
	var daemonSets appsv1.DaemonSetList
	if c.list(ctx, "daemonsets", &daemonSets) {
		for _, item := range daemonSets.Items {
			observations = appendIf(observations, rolloutObservation("DaemonSet", item.ObjectMeta,
				item.Status.DesiredNumberScheduled, item.Status.UpdatedNumberScheduled, item.Status.NumberReady, item.Status.NumberAvailable))
		}
	}
	now := c.now()
	var pods corev1.PodList
	if c.list(ctx, "pods", &pods) {
		for _, item := range pods.Items {
			observations = appendIf(observations, podObservation(item, now, c.limits.MinAge))
		}
	}
	var jobs batchv1.JobList
	if c.list(ctx, "jobs", &jobs) {
		for _, item := range jobs.Items {
			observations = appendIf(observations, jobObservation(item))
		}
	}
	var claims corev1.PersistentVolumeClaimList
	if c.list(ctx, "persistentvolumeclaims", &claims) {
		for _, item := range claims.Items {
			if item.Status.Phase == corev1.ClaimPending {
				observations = append(observations, "PersistentVolumeClaim "+key(item.ObjectMeta)+" is Pending")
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

func key(meta metav1.ObjectMeta) string { return meta.Namespace + "/" + meta.Name }

// replicas is a Deployment's or StatefulSet's requested count; Kubernetes
// defaults a missing one to 1.
func replicas(requested *int32) int32 {
	if requested == nil {
		return 1
	}
	return *requested
}

func (c *finishCheck) kubectl(ctx context.Context, args ...string) ([]byte, bool) {
	return kubectl(ctx, c.shell, args...)
}

// kubectl runs the real kubectl in the sandbox through a login shell, like the
// agent's bash tool, so it sees the same environment. Arguments, which may
// come from the model, are passed as positional parameters, never as shell
// text. It returns standard output, or standard error when kubectl fails.
func kubectl(ctx context.Context, shell common.Shell, args ...string) ([]byte, bool) {
	result, err := shell.Exec(ctx, command.Spec{Program: "bash", Args: append([]string{"-lc", `kubectl "$@"`, "kubectl"}, args...)})
	if err != nil || result.ExitCode != 0 {
		return []byte(result.Stderr), false
	}
	return []byte(result.Stdout), true
}

// list reads one resource in all namespaces into list.
func (c *finishCheck) list(ctx context.Context, resource string, list any) bool {
	output, ok := c.kubectl(ctx, "get", resource, "--all-namespaces", "-o", "json")
	return ok && json.Unmarshal(output, list) == nil
}

func rolloutObservation(kind string, meta metav1.ObjectMeta, desired, updated, ready, available int32) string {
	if updated >= desired && ready >= desired && available >= desired {
		return ""
	}
	return fmt.Sprintf("%s %s: %d requested, %d updated, %d ready, %d available", kind, key(meta), desired, updated, ready, available)
}

func podObservation(pod corev1.Pod, now time.Time, minAge time.Duration) string {
	name := "Pod " + key(pod.ObjectMeta)
	if deleted := pod.DeletionTimestamp; deleted != nil {
		if age := now.Sub(deleted.Time); age > minAge {
			return fmt.Sprintf("%s has been Terminating for %ds", name, int(age.Seconds()))
		}
		return ""
	}
	switch pod.Status.Phase {
	case corev1.PodSucceeded, corev1.PodFailed:
		return ""
	}
	for _, container := range pod.Status.ContainerStatuses {
		if waiting := container.State.Waiting; waiting != nil && waiting.Reason == "CrashLoopBackOff" {
			return fmt.Sprintf("%s: container %s is in CrashLoopBackOff", name, container.Name)
		}
	}
	if pod.Status.Phase == corev1.PodPending {
		if age := now.Sub(pod.CreationTimestamp.Time); age > minAge {
			return fmt.Sprintf("%s has been Pending for %ds", name, int(age.Seconds()))
		}
		return ""
	}
	for _, condition := range pod.Status.Conditions {
		if condition.Type == corev1.PodReady && condition.Status != corev1.ConditionTrue {
			if age := now.Sub(condition.LastTransitionTime.Time); age > minAge {
				return fmt.Sprintf("%s has not been Ready for %ds", name, int(age.Seconds()))
			}
		}
	}
	return ""
}

func jobObservation(job batchv1.Job) string {
	for _, condition := range job.Status.Conditions {
		if condition.Type == batchv1.JobFailed && condition.Status == corev1.ConditionTrue {
			return fmt.Sprintf("Job %s failed (%s)", key(job.ObjectMeta), condition.Reason)
		}
	}
	return ""
}

// warningEvents lists recent Warning events outside the system namespaces,
// once per object and reason, whose object still exists.
func (c *finishCheck) warningEvents(ctx context.Context, now time.Time) []string {
	var events corev1.EventList
	output, ok := c.kubectl(ctx, "get", "events", "--all-namespaces", "--field-selector", "type=Warning", "-o", "json")
	if !ok || json.Unmarshal(output, &events) != nil {
		return nil
	}
	seen := map[string]bool{}
	exists := map[string]bool{}
	var observations []string
	for _, event := range events.Items {
		if slices.Contains(systemNamespaces, event.Namespace) {
			continue
		}
		if last := lastSeen(event); last.IsZero() || now.Sub(last) > c.limits.EventWindow {
			continue
		}
		involved := event.InvolvedObject
		object := event.Namespace + "/" + involved.Kind + "/" + involved.Name
		if seen[object+"/"+event.Reason] {
			continue
		}
		seen[object+"/"+event.Reason] = true
		if _, checked := exists[object]; !checked {
			exists[object] = c.exists(ctx, involved.Kind, involved.Name, event.Namespace)
		}
		if !exists[object] {
			continue
		}
		message := strings.Join(strings.Fields(event.Message), " ")
		if len(message) > eventMessageBytes {
			message = strings.ToValidUTF8(message[:eventMessageBytes], "") + "…"
		}
		observations = append(observations, fmt.Sprintf("Warning event on %s %s/%s: %s: %s",
			involved.Kind, event.Namespace, involved.Name, event.Reason, message))
	}
	return observations
}

// lastSeen is when an event last happened; which field holds it depends on
// the API version that recorded the event.
func lastSeen(event corev1.Event) time.Time {
	switch {
	case event.Series != nil && !event.Series.LastObservedTime.IsZero():
		return event.Series.LastObservedTime.Time
	case !event.LastTimestamp.IsZero():
		return event.LastTimestamp.Time
	default:
		return event.EventTime.Time
	}
}

// exists reports whether an object can still be read. Only a NotFound answer
// counts as gone: an object the check cannot read is kept.
func (c *finishCheck) exists(ctx context.Context, kind, name, namespace string) bool {
	output, ok := c.kubectl(ctx, "get", kind, name, "-n", namespace, "-o", "name")
	return ok || !strings.Contains(string(output), "NotFound")
}
