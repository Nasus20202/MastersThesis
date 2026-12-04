package harness

import (
	"context"
	"strings"
	"testing"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"
)

func TestInspectSummarisesAPodWithOwnersAndNode(t *testing.T) {
	shell := &scriptedShell{answers: []*answer{
		{prefix: "get pod web-1 -o json -n shop", outputs: []string{`{"kind":"Pod","metadata":{"name":"web-1","namespace":"shop","finalizers":["example.com/hold"],"deletionTimestamp":"2026-12-04T11:00:00Z","ownerReferences":[{"kind":"ReplicaSet","name":"web-7f","controller":true}]},
			"spec":{"nodeName":"worker"},
			"status":{"phase":"Running","conditions":[{"type":"PodScheduled","status":"True"},{"type":"Ready","status":"False","reason":"ContainersNotReady","message":"containers with unready status: [web]"}],
			"containerStatuses":[{"name":"web","ready":false,"restartCount":5,"state":{"waiting":{"reason":"CrashLoopBackOff","message":"back-off 5m0s"}},"lastState":{"terminated":{"reason":"Error","exitCode":1}}}]}}`}},
		{prefix: "get ReplicaSet web-7f -o json -n shop", outputs: []string{`{"kind":"ReplicaSet","metadata":{"name":"web-7f","namespace":"shop","ownerReferences":[{"kind":"Deployment","name":"web","controller":true}]},"status":{"replicas":1,"readyReplicas":0}}`}},
		{prefix: "get Deployment web -o json -n shop", outputs: []string{`{"kind":"Deployment","metadata":{"name":"web","namespace":"shop"},"status":{"replicas":1,"availableReplicas":0,"conditions":[{"type":"Available","status":"False","reason":"MinimumReplicasUnavailable"}]}}`}},
		{prefix: "get node worker -o json", outputs: []string{`{"kind":"Node","metadata":{"name":"worker"},"spec":{"unschedulable":true,"taints":[{"key":"node.kubernetes.io/unschedulable","effect":"NoSchedule"}]},"status":{"conditions":[{"type":"MemoryPressure","status":"False"},{"type":"Ready","status":"True"}]}}`}},
		{prefix: "get events --field-selector involvedObject.kind=Pod,involvedObject.name=web-1", outputs: []string{`{"items":[{"type":"Warning","reason":"BackOff","message":"Back-off restarting failed container","count":7,"lastTimestamp":"2026-12-04T11:00:00Z"}]}`}},
		{prefix: "get events", outputs: []string{`{"items":[]}`}},
	}}
	recorder := common.NewRecorder(inspectMechanism)

	result := inspectTool{shell: shell, recorder: recorder}.Execute(context.Background(), call("inspect", `{"kind":"pod","name":"web-1","namespace":"shop"}`))

	require.NoError(t, result.Error)
	assert.Equal(t, `Pod shop/web-1
Deletion requested at 2026-12-04T11:00:00Z
Finalizers: example.com/hold
Status: phase Running
Container web: ready=false, restarts=5, waiting: CrashLoopBackOff (back-off 5m0s); last terminated: Error, exit code 1
Conditions: PodScheduled=True, Ready=False
First unmet condition: Ready=False (ContainersNotReady): containers with unready status: [web]
Recent events:
- Warning BackOff: Back-off restarting failed container (x7)

Owned by ReplicaSet shop/web-7f
Status: replicas 1, readyReplicas 0

Owned by Deployment shop/web
Status: replicas 1, availableReplicas 0
Conditions: Available=False

Node worker (unschedulable)
Taints: node.kubernetes.io/unschedulable:NoSchedule
Conditions: MemoryPressure=False, Ready=True`, result.Content)
	assert.Len(t, recorder.Firings(), 1)
}

func TestInspectLimitsOutputAndReportsErrors(t *testing.T) {
	big := `{"kind":"ConfigMap","metadata":{"name":"c","namespace":"d","finalizers":["` + strings.Repeat("f", 10000) + `"]}}`
	shell := &scriptedShell{answers: []*answer{{prefix: "get configmap c", outputs: []string{big}}, {prefix: "get events", outputs: []string{`{"items":[]}`}}}}
	tool := inspectTool{shell: shell, recorder: common.NewRecorder(inspectMechanism)}

	result := tool.Execute(context.Background(), call("inspect", `{"kind":"configmap","name":"c","namespace":"d"}`))
	assert.LessOrEqual(t, len(result.Content), inspectMaxBytes)
	assert.True(t, strings.HasSuffix(result.Content, truncatedMarker))

	result = tool.Execute(context.Background(), call("inspect", `{"kind":"pod","name":"gone","namespace":"d"}`))
	assert.EqualError(t, result.Error, "Error from server (NotFound): not found")
}
