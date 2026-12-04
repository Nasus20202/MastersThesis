package common

import (
	"context"
	"testing"
	"time"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"
)

func stopResult(content string) inference.Result {
	return inference.Result{Message: inference.Message{Role: "assistant", Content: content}, FinishReason: "stop"}
}

func toolCallResult(id string) inference.Result {
	return inference.Result{
		Message:      inference.Message{Role: "assistant", ToolCalls: []inference.ToolCall{{ID: id, Type: "function", Name: "fixture", Arguments: "{}"}}},
		FinishReason: "tool_calls",
	}
}

// turnTool records the turn its calls run in and fires a mechanism.
type turnTool struct {
	recorder *Recorder
	turns    []int
}

func (*turnTool) Definition() inference.Tool { return inference.Tool{Name: "fixture"} }

func (t *turnTool) Execute(ctx context.Context, _ inference.ToolCall) ToolResult {
	t.turns = append(t.turns, TurnFrom(ctx))
	t.recorder.Fire(ctx, "F", "notice")
	return ToolResult{Content: "ok"}
}

func TestBeforeStopContinuesTheAttemptWithAUserMessage(t *testing.T) {
	client := &loopClient{results: []inference.Result{stopResult("Done."), toolCallResult("call-1"), stopResult("Done again.")}}
	recorder := NewRecorder("A", "F")
	tool := &turnTool{recorder: recorder}
	stops := 0
	condition, err := NewHookedCondition("harness", client, []Tool{tool}, Config{MaxTurns: 5, MaxToolCalls: 5}, "System.", Hooks{
		BeforeStop: func(ctx context.Context) string {
			stops++
			if stops > 1 {
				return ""
			}
			recorder.Fire(ctx, "A", "Look again.")
			return "Look again."
		},
		Recorder: recorder,
	})
	require.NoError(t, err)

	result, err := condition.Run(context.Background(), "Fix it.")
	require.NoError(t, err)

	assert.Equal(t, TerminationCompleted, result.Termination)
	assert.Equal(t, 3, result.Turns, "the hook message is not a turn; the model's answers are")
	assert.Equal(t, 2, stops)
	require.Len(t, client.requests, 3)
	second := client.requests[1].messages
	assert.Equal(t, inference.Message{Role: "user", Content: "Look again."}, second[len(second)-1])
	assert.Equal(t, []int{2}, tool.turns)
	require.NotNil(t, result.Harness)
	assert.Equal(t, map[string]int{"A": 1, "F": 1}, result.Harness.Counts)
	assert.Equal(t, []Firing{{Mechanism: "A", Turn: 1, Text: "Look again."}, {Mechanism: "F", Turn: 2, Text: "notice"}}, result.Harness.Firings)
}

func TestBeforeStopIsSkippedWithoutRemainingTurns(t *testing.T) {
	client := &loopClient{results: []inference.Result{toolCallResult("call-1"), stopResult("Done.")}}
	called := false
	condition, err := NewHookedCondition("harness", client, []Tool{&turnTool{recorder: NewRecorder()}}, Config{MaxTurns: 2, MaxToolCalls: 5}, "", Hooks{
		BeforeStop: func(context.Context) string { called = true; return "continue" },
	})
	require.NoError(t, err)

	result, err := condition.Run(context.Background(), "Fix it.")
	require.NoError(t, err)
	assert.False(t, called)
	assert.Equal(t, TerminationCompleted, result.Termination)
	assert.Nil(t, result.Harness)
}

func TestBeforeStopIsSkippedForOtherFinishReasons(t *testing.T) {
	client := &loopClient{results: []inference.Result{{Message: inference.Message{Role: "assistant", Content: "cut"}, FinishReason: "length"}}}
	called := false
	condition, err := NewHookedCondition("harness", client, []Tool{&turnTool{recorder: NewRecorder()}}, Config{MaxTurns: 5, MaxToolCalls: 5}, "", Hooks{
		BeforeStop: func(context.Context) string { called = true; return "continue" },
	})
	require.NoError(t, err)

	result, err := condition.Run(context.Background(), "Fix it.")
	require.NoError(t, err)
	assert.False(t, called)
	assert.Equal(t, TerminationTokenLimit, result.Termination)
}

func TestRecorderReportsMechanismsThatNeverFired(t *testing.T) {
	client := &loopClient{results: []inference.Result{stopResult("Done.")}}
	condition, err := NewHookedCondition("harness", client, []Tool{&turnTool{recorder: NewRecorder()}}, Config{MaxTurns: 5, MaxToolCalls: 5}, "", Hooks{Recorder: NewRecorder("A", "F")})
	require.NoError(t, err)

	result, err := condition.Run(context.Background(), "Fix it.")
	require.NoError(t, err)
	assert.Equal(t, &MechanismEvidence{Counts: map[string]int{"A": 0, "F": 0}, Firings: []Firing{}}, result.Harness)
}

func TestStartRunsOnceWhenTheAttemptStarts(t *testing.T) {
	var starts []time.Time
	before := time.Now()
	client := &loopClient{results: []inference.Result{stopResult("Done.")}}
	tool := &turnTool{recorder: NewRecorder()}
	condition, err := NewHookedCondition("harness", client, []Tool{tool}, Config{MaxTurns: 5, MaxToolCalls: 5}, "System.", Hooks{
		Start: func(started time.Time) { starts = append(starts, started) },
	})
	require.NoError(t, err)

	_, err = condition.Run(context.Background(), "Fix it.")
	require.NoError(t, err)
	require.Len(t, starts, 1)
	assert.False(t, starts[0].Before(before))
}
