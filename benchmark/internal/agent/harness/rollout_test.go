package harness

import (
	"context"
	"testing"
	"time"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"
)

// fakeClock advances only when the tool sleeps.
type fakeClock struct{ now time.Time }

func (c *fakeClock) Now() time.Time { return c.now }

func (c *fakeClock) Sleep(_ context.Context, duration time.Duration) error {
	c.now = c.now.Add(duration)
	return nil
}

func newRolloutTool(shell common.Shell, recorder *common.Recorder) rolloutTool {
	clock := &fakeClock{now: checkNow}
	return rolloutTool{shell: shell, recorder: recorder, now: clock.Now, sleep: clock.Sleep}
}

func TestRolloutWaitReportsACompletedRollout(t *testing.T) {
	shell := &scriptedShell{answers: []*answer{{prefix: "get deployment app -n shop", outputs: []string{
		`{"kind":"Deployment","metadata":{"name":"app","namespace":"shop","generation":2},"spec":{"replicas":2},"status":{"observedGeneration":1}}`,
		`{"kind":"Deployment","metadata":{"name":"app","namespace":"shop","generation":2},"spec":{"replicas":2},"status":{"observedGeneration":2,"replicas":3,"updatedReplicas":2,"readyReplicas":2,"availableReplicas":2}}`,
		`{"kind":"Deployment","metadata":{"name":"app","namespace":"shop","generation":2},"spec":{"replicas":2},"status":{"observedGeneration":2,"replicas":2,"updatedReplicas":2,"readyReplicas":2,"availableReplicas":2}}`,
	}}}}
	recorder := common.NewRecorder(rolloutMechanism)
	tool := newRolloutTool(shell, recorder)

	result := tool.Execute(context.Background(), call("rollout_wait", `{"kind":"Deployment","name":"app","namespace":"shop"}`))

	require.NoError(t, result.Error)
	assert.Equal(t, "Rollout of deployment shop/app completed: 2 requested, 2 updated, 2 ready, 2 available.", result.Content)
	assert.Len(t, shell.calls, 3, "an old generation and old Pods keep it waiting")
	assert.Equal(t, []common.Firing{{Mechanism: rolloutMechanism, Text: result.Content}}, recorder.Firings())
}

func TestRolloutWaitExplainsAnIncompleteRollout(t *testing.T) {
	shell := &scriptedShell{answers: []*answer{
		{prefix: "get deployment app -n shop", outputs: []string{`{"kind":"Deployment","metadata":{"name":"app","namespace":"shop","generation":1},"spec":{"replicas":2,"selector":{"matchLabels":{"tier":"web","app":"shop"}}},"status":{"observedGeneration":1,"replicas":2,"updatedReplicas":2,"readyReplicas":1,"availableReplicas":1}}`}},
		{prefix: "get pods -n shop -l app=shop,tier=web", outputs: []string{`{"items":[
			{"kind":"Pod","metadata":{"name":"app-1","namespace":"shop"},"status":{"phase":"Running","conditions":[{"type":"Ready","status":"True"}]}},
			{"kind":"Pod","metadata":{"name":"app-2","namespace":"shop"},"status":{"phase":"Pending","conditions":[{"type":"Ready","status":"False"}],"containerStatuses":[{"name":"web","state":{"waiting":{"reason":"ImagePullBackOff"}}}]}}]}`}},
		{prefix: "get events --field-selector involvedObject.kind=Pod,involvedObject.name=app-2", outputs: []string{`{"items":[
			{"type":"Normal","reason":"Pulling","message":"Pulling image","lastTimestamp":"2026-12-04T11:00:00Z"},
			{"type":"Warning","reason":"Failed","message":"Failed to pull image \"web:v9\"","count":4,"lastTimestamp":"2026-12-04T11:01:00Z"}]}`}},
	}}
	tool := newRolloutTool(shell, common.NewRecorder(rolloutMechanism))

	result := tool.Execute(context.Background(), call("rollout_wait", `{"kind":"deployment","name":"app","namespace":"shop","timeout_seconds":4}`))

	assert.Equal(t, `Rollout of deployment shop/app did not complete within 4s: 2 requested, 2 updated, 1 ready, 1 available.
Pods not ready:
- Pod app-2: Pending, container web waiting (ImagePullBackOff); last event: Warning Failed: Failed to pull image "web:v9" (x4)`, result.Content)
	assert.Len(t, shell.calls, 5, "polls at 0, 2 and 4 s, then Pods and events")
}

func TestRolloutWaitCapsTheTimeoutAndChecksArguments(t *testing.T) {
	shell := &scriptedShell{answers: []*answer{{prefix: "get daemonset agent", outputs: []string{`{"kind":"DaemonSet","metadata":{"name":"agent","namespace":"ops"},"status":{"desiredNumberScheduled":1}}`}}}}
	tool := newRolloutTool(shell, common.NewRecorder(rolloutMechanism))

	result := tool.Execute(context.Background(), call("rollout_wait", `{"kind":"daemonset","name":"agent","namespace":"ops","timeout_seconds":600}`))
	assert.Contains(t, result.Content, "did not complete within 50s")
	assert.Len(t, shell.calls, 26, "polls every 2 s from 0 to 50 s")

	result = tool.Execute(context.Background(), call("rollout_wait", `{"kind":"job","name":"x","namespace":"ops"}`))
	require.Error(t, result.Error)
	result = tool.Execute(context.Background(), call("rollout_wait", `{"kind":"deployment","name":"missing","namespace":"ops"}`))
	assert.EqualError(t, result.Error, "Error from server (NotFound): not found")
}
