package harness

import (
	"context"
	"strings"
	"testing"
	"time"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/command"
	"github.com/stretchr/testify/assert"
)

var checkNow = time.Date(2026, 12, 4, 12, 0, 0, 0, time.UTC)

// checkStart is when the attempt started: 11:55 to the second, as events
// record it.
var checkStart = time.Date(2026, 12, 4, 11, 55, 0, 400, time.UTC)

// clusterShell answers the check's kubectl queries with fixed JSON per
// resource; a missing resource fails like a refused query.
type clusterShell struct {
	lists    map[string]string
	missing  []string
	commands []string
}

func (s *clusterShell) Exec(_ context.Context, spec command.Spec) (command.Result, error) {
	line := strings.Join(spec.Args, " ")
	s.commands = append(s.commands, line)
	query := strings.Join(spec.Args[3:], " ")
	for _, object := range s.missing {
		if strings.HasPrefix(query, "get "+object+" ") {
			return command.Result{ExitCode: 1, Stderr: `Error from server (NotFound): pods "x" not found`}, nil
		}
	}
	for resource, output := range s.lists {
		if strings.HasPrefix(query, "get "+resource+" ") {
			return command.Result{Stdout: output}, nil
		}
	}
	return command.Result{ExitCode: 1, Stderr: "forbidden"}, nil
}

func healthyCluster() map[string]string {
	return map[string]string{
		"deployments":            `{"items":[{"kind":"Deployment","metadata":{"name":"app","namespace":"default"},"spec":{"replicas":2},"status":{"updatedReplicas":2,"readyReplicas":2,"availableReplicas":2}}]}`,
		"statefulsets":           `{"items":[]}`,
		"daemonsets":             `{"items":[]}`,
		"pods":                   `{"items":[{"kind":"Pod","metadata":{"name":"app-1","namespace":"default","creationTimestamp":"2026-12-04T11:00:00Z"},"status":{"phase":"Running","conditions":[{"type":"Ready","status":"True","lastTransitionTime":"2026-12-04T11:01:00Z"}]}}]}`,
		"jobs":                   `{"items":[]}`,
		"persistentvolumeclaims": `{"items":[]}`,
		"events":                 `{"items":[]}`,
	}
}

func newCheck(shell common.Shell) (*finishCheck, *common.Recorder) {
	recorder := common.NewRecorder(checkMechanism)
	return &finishCheck{shell: shell, recorder: recorder, limits: testCheckLimits, start: checkStart, now: func() time.Time { return checkNow }}, recorder
}

// testCheckLimits are the limits of the frozen spec (D-067), as in config.yaml.
var testCheckLimits = CheckLimits{MaxFirings: 2, MaxBytes: 2048, MinAge: time.Minute, Timeout: 30 * time.Second}

func TestCheckIsSilentOnAHealthyCluster(t *testing.T) {
	shell := &clusterShell{lists: healthyCluster()}
	check, recorder := newCheck(shell)

	assert.Empty(t, check.run(context.Background()))
	assert.Empty(t, recorder.Firings())
	for _, line := range shell.commands {
		assert.True(t, strings.HasPrefix(line, `-lc kubectl "$@" kubectl get `), line)
	}
}

func TestCheckListsUnreadyStateAsFacts(t *testing.T) {
	lists := healthyCluster()
	lists["deployments"] = `{"items":[
		{"kind":"Deployment","metadata":{"name":"app","namespace":"default"},"spec":{"replicas":3},"status":{"updatedReplicas":3,"readyReplicas":2,"availableReplicas":2}},
		{"kind":"Deployment","metadata":{"name":"coredns","namespace":"kube-system"},"spec":{"replicas":2},"status":{}}]}`
	lists["daemonsets"] = `{"items":[{"kind":"DaemonSet","metadata":{"name":"agent","namespace":"ops"},"status":{"desiredNumberScheduled":1,"updatedNumberScheduled":1,"numberReady":1,"numberAvailable":1}}]}`
	lists["pods"] = `{"items":[
		{"kind":"Pod","metadata":{"name":"app-2","namespace":"default","creationTimestamp":"2026-12-04T11:50:00Z"},"status":{"phase":"Pending"}},
		{"kind":"Pod","metadata":{"name":"app-3","namespace":"default","creationTimestamp":"2026-12-04T11:59:30Z"},"status":{"phase":"Pending"}},
		{"kind":"Pod","metadata":{"name":"web-1","namespace":"shop","creationTimestamp":"2026-12-04T11:00:00Z"},"status":{"phase":"Running","containerStatuses":[{"name":"web","state":{"waiting":{"reason":"CrashLoopBackOff"}}}]}},
		{"kind":"Pod","metadata":{"name":"old-1","namespace":"shop","creationTimestamp":"2026-12-04T10:00:00Z","deletionTimestamp":"2026-12-04T11:55:00Z"},"status":{"phase":"Running"}}]}`
	lists["jobs"] = `{"items":[{"kind":"Job","metadata":{"name":"report","namespace":"default"},"status":{"conditions":[{"type":"Failed","status":"True","reason":"DeadlineExceeded"}]}}]}`
	lists["persistentvolumeclaims"] = `{"items":[{"kind":"PersistentVolumeClaim","metadata":{"name":"data","namespace":"default"},"status":{"phase":"Pending"}}]}`
	lists["events"] = `{"items":[
		{"metadata":{"namespace":"default"},"involvedObject":{"kind":"Pod","name":"app-2"},"reason":"FailedScheduling","message":"0/1 nodes   are available","lastTimestamp":"2026-12-04T11:58:00Z"},
		{"metadata":{"namespace":"default"},"involvedObject":{"kind":"Pod","name":"app-2"},"reason":"FailedScheduling","message":"repeat","lastTimestamp":"2026-12-04T11:59:00Z"},
		{"metadata":{"namespace":"default"},"involvedObject":{"kind":"Pod","name":"gone"},"reason":"BackOff","message":"old","lastTimestamp":"2026-12-04T11:40:00Z"},
		{"metadata":{"namespace":"default"},"involvedObject":{"kind":"Pod","name":"app-old"},"reason":"Failed","message":"replaced","lastTimestamp":"2026-12-04T11:59:00Z"},
		{"metadata":{"namespace":"kube-system"},"involvedObject":{"kind":"Node","name":"node"},"reason":"FailedScheduling","message":"boot","lastTimestamp":"2026-12-04T11:54:59Z"},
		{"metadata":{"namespace":"kube-system"},"involvedObject":{"kind":"Pod","name":"coredns-1"},"reason":"BackOff","message":"since start","lastTimestamp":"2026-12-04T11:55:00Z"}]}`
	check, recorder := newCheck(&clusterShell{lists: lists, missing: []string{"Pod app-old"}})

	text := check.run(context.Background())

	assert.Equal(t, `Before you finish, the cluster shows:
- Deployment default/app: 3 requested, 3 updated, 2 ready, 2 available
- Deployment kube-system/coredns: 2 requested, 0 updated, 0 ready, 0 available
- Pod default/app-2 has been Pending for 600s
- Pod shop/web-1: container web is in CrashLoopBackOff
- Pod shop/old-1 has been Terminating for 300s
- Job default/report failed (DeadlineExceeded)
- PersistentVolumeClaim default/data is Pending
- Warning event on Pod default/app-2: FailedScheduling: 0/1 nodes are available
- Warning event on Pod kube-system/coredns-1: BackOff: since start
Decide whether these belong to your task; continue if they do.`, text)
	assert.Equal(t, []common.Firing{{Mechanism: checkMechanism, Text: text}}, recorder.Firings())
}

func TestCheckFiresAtMostTwiceAndSkipsFailedQueries(t *testing.T) {
	lists := map[string]string{"persistentvolumeclaims": `{"items":[{"kind":"PersistentVolumeClaim","metadata":{"name":"data","namespace":"default"},"status":{"phase":"Pending"}}]}`}
	check, recorder := newCheck(&clusterShell{lists: lists})

	assert.NotEmpty(t, check.run(context.Background()))
	assert.NotEmpty(t, check.run(context.Background()))
	assert.Empty(t, check.run(context.Background()))
	assert.Len(t, recorder.Firings(), 2)
}

func TestCheckMessageStaysWithin2KiB(t *testing.T) {
	var items []string
	for index := range 100 {
		items = append(items, `{"kind":"PersistentVolumeClaim","metadata":{"name":"claim-`+strings.Repeat("x", 20)+string(rune('a'+index%26))+`","namespace":"default"},"status":{"phase":"Pending"}}`)
	}
	check, _ := newCheck(&clusterShell{lists: map[string]string{"persistentvolumeclaims": `{"items":[` + strings.Join(items, ",") + `]}`}})

	text := check.run(context.Background())
	assert.LessOrEqual(t, len(text), testCheckLimits.MaxBytes)
	assert.Contains(t, text, " more\n")
	assert.True(t, strings.HasSuffix(text, checkEnding))
}
