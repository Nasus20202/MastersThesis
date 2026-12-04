package harness

import (
	"context"
	"encoding/json"
	"fmt"
	"strings"
	"testing"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"
)

// echoTool returns a fixed output for any call to the named tool.
type echoTool struct {
	name   string
	output string
}

func (t *echoTool) Definition() inference.Tool { return inference.Tool{Name: t.name} }

func (t *echoTool) Execute(context.Context, inference.ToolCall) common.ToolResult {
	return common.ToolResult{Content: t.output}
}

func bashCall(command string) inference.ToolCall {
	arguments, _ := json.Marshal(map[string]string{"command": command})
	return inference.ToolCall{ID: "call", Type: "function", Name: "bash", Arguments: string(arguments)}
}

var loopNoticeText = fmt.Sprintf(loopNoticeFormat, 3)

func newLoopTools(recorder *common.Recorder) (loopTool, loopTool, *echoTool) {
	state := newLoopState(recorder, 3)
	bash := &echoTool{name: "bash", output: "exit_code: 0\nstdout:\nNAME READY\nstderr:\n"}
	return loopTool{Tool: bash, state: state}, loopTool{Tool: &echoTool{name: "write_file"}, state: state}, bash
}

func TestLoopNoticeFiresOnTheThirdIdenticalResultOnce(t *testing.T) {
	recorder := common.NewRecorder(loopMechanism)
	bash, _, _ := newLoopTools(recorder)
	ctx := context.Background()
	get := bashCall("kubectl get pods -n default")

	assert.NotContains(t, bash.Execute(ctx, get).Content, loopNoticeText)
	assert.NotContains(t, bash.Execute(ctx, get).Content, loopNoticeText)
	third := bash.Execute(ctx, get).Content
	assert.True(t, strings.HasSuffix(third, "stderr:\n"+loopNoticeText), third)
	assert.NotContains(t, bash.Execute(ctx, get).Content, loopNoticeText, "once per command per attempt")
	assert.Len(t, recorder.Firings(), 1)
}

func TestLoopNoticeIgnoresAgesAndTimestamps(t *testing.T) {
	recorder := common.NewRecorder(loopMechanism)
	bash, _, echo := newLoopTools(recorder)
	ctx := context.Background()
	get := bashCall("kubectl get pods")

	echo.output = "app-1   0/1   CrashLoopBackOff   4 (50s ago)   5m10s\n2026-12-04T11:00:00Z started"
	bash.Execute(ctx, get)
	echo.output = "app-1   0/1   CrashLoopBackOff   4 (62s ago)   5m22s\n2026-12-04T11:00:12Z started"
	bash.Execute(ctx, get)
	echo.output = "app-1   0/1   CrashLoopBackOff   4 (1m14s ago)   5m34s\n2026-12-04 11:00:24 started"
	result := bash.Execute(ctx, get)

	assert.Contains(t, result.Content, loopNoticeText)
	assert.Contains(t, result.Content, "5m34s", "the model sees the real output")
	echo.output = "app-1   0/1   CrashLoopBackOff   5 (2s ago)   5m40s\n2026-12-04 11:00:30 started"
	bash.Execute(ctx, get)
	assert.Len(t, recorder.Firings(), 1, "the notice fires once per command")
}

func TestLoopNoticeNeedsTheSameOutput(t *testing.T) {
	recorder := common.NewRecorder(loopMechanism)
	bash, _, echo := newLoopTools(recorder)
	ctx := context.Background()
	get := bashCall("kubectl get pods")

	bash.Execute(ctx, get)
	bash.Execute(ctx, get)
	echo.output = "changed"
	assert.NotContains(t, bash.Execute(ctx, get).Content, loopNoticeText)
	assert.Empty(t, recorder.Firings())
}

func TestLoopNoticeResetsOnWrites(t *testing.T) {
	ctx := context.Background()
	get := bashCall("kubectl get pods")
	writes := map[string]func(bash, file loopTool){
		"kubectl write":   func(bash, _ loopTool) { bash.Execute(ctx, bashCall("kubectl -n default patch deployment app -p '{}'")) },
		"rollout restart": func(bash, _ loopTool) { bash.Execute(ctx, bashCall("kubectl rollout restart deployment/app")) },
		"file tool":       func(_, file loopTool) { file.Execute(ctx, inference.ToolCall{Name: "write_file"}) },
		"reset":           func(bash, _ loopTool) { bash.state.reset() },
	}
	for name, write := range writes {
		t.Run(name, func(t *testing.T) {
			recorder := common.NewRecorder(loopMechanism)
			bash, file, _ := newLoopTools(recorder)
			bash.Execute(ctx, get)
			bash.Execute(ctx, get)
			write(bash, file)
			assert.NotContains(t, bash.Execute(ctx, get).Content, loopNoticeText)
			assert.Empty(t, recorder.Firings())
		})
	}
}

func TestLoopNoticeExemptsWaitingCommands(t *testing.T) {
	for _, command := range []string{"kubectl rollout status deployment/app", "kubectl wait --for=condition=Ready pod -l app=x", "sleep 10; kubectl get pods"} {
		recorder := common.NewRecorder(loopMechanism)
		bash, _, _ := newLoopTools(recorder)
		for range 4 {
			assert.NotContains(t, bash.Execute(context.Background(), bashCall(command)).Content, loopNoticeText, command)
		}
	}
}

func TestKubectlVerbClassification(t *testing.T) {
	assert.True(t, isWrite("kubectl --namespace shop set resources deployment/app --requests=cpu=100m"))
	assert.True(t, isWrite("cat x.yaml | kubectl apply -f -"))
	assert.True(t, isWrite("kubectl rollout undo deployment/app"))
	assert.False(t, isWrite("kubectl rollout history deployment/app"))
	assert.False(t, isWrite("kubectl get pods -o yaml | grep image"))
	assert.False(t, isWrite("kubectl -n create get pods"), "a namespace named like a verb is a flag value")
}

func TestHarnessRecordsMechanismsInTheAttempt(t *testing.T) {
	lists := map[string]string{"persistentvolumeclaims": `{"items":[{"kind":"PersistentVolumeClaim","metadata":{"name":"data","namespace":"default"},"status":{"phase":"Pending"}}]}`}
	client := &scriptedClient{results: []inference.Result{
		{Message: inference.Message{Role: "assistant", Content: "Done."}, FinishReason: "stop"},
		{Message: inference.Message{Role: "assistant", Content: "Still done."}, FinishReason: "stop"},
		{Message: inference.Message{Role: "assistant", Content: "Really done."}, FinishReason: "stop"},
	}}
	agent, err := New(client, &clusterShell{lists: lists}, common.Config{MaxTurns: 5, MaxToolCalls: 5}, "", nil, testSearch(t), Mechanisms{CheckBeforeFinishing: true, LoopNotice: true, Check: testCheckLimits, LoopRepeats: 3})
	require.NoError(t, err)

	result, err := agent.Run(context.Background(), "Fix it.")
	require.NoError(t, err)
	assert.Equal(t, 3, result.Turns)
	require.NotNil(t, result.Harness)
	assert.Equal(t, map[string]int{checkMechanism: 2, loopMechanism: 0}, result.Harness.Counts)
	assert.Equal(t, 1, result.Harness.Firings[0].Turn)
	assert.Equal(t, 2, result.Harness.Firings[1].Turn)
	assert.Contains(t, client.last[len(client.last)-1].Content, "PersistentVolumeClaim default/data is Pending")
}

// scriptedClient returns its results in order and keeps the last request.
type scriptedClient struct {
	results []inference.Result
	calls   int
	last    []inference.Message
}

func (c *scriptedClient) Chat(_ context.Context, messages []inference.Message, _ []inference.Tool, _ inference.Options) (inference.Result, error) {
	c.last = append([]inference.Message(nil), messages...)
	result := c.results[min(c.calls, len(c.results)-1)]
	c.calls++
	return result, nil
}
