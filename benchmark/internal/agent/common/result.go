package common

import (
	"context"
	"errors"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
)

const (
	TerminationCompleted    = "completed"
	TerminationTurnLimit    = "turn_limit"
	TerminationToolLimit    = "tool_limit"
	TerminationTokenLimit   = "token_limit"
	TerminationFinishReason = "finish_reason"
	TerminationInference    = "inference_error"
	TerminationCancellation = "cancellation"
	TerminationTimeout      = "timeout"
)

type ResponseEvidence struct {
	Response        inference.Result `json:"response"`
	DurationSeconds float64          `json:"duration_seconds"`
}

// TokenUsage sums all responses. PeakContextTokens is the largest single
// response's prompt plus completion.
type TokenUsage struct {
	PromptTokens      int `json:"prompt_tokens"`
	CompletionTokens  int `json:"completion_tokens"`
	TotalTokens       int `json:"total_tokens"`
	CachedTokens      int `json:"cached_tokens,omitempty"`
	PeakContextTokens int `json:"peak_context_tokens"`
}

// Result is the evidence of one Run. ContextOverflow marks an attempt that ran
// out of context; a rejected request reports no usage, so PeakContextTokens then
// underestimates it.
type Result struct {
	Condition       string              `json:"condition,omitempty"`
	Task            string              `json:"task"`
	Inference       inference.Metadata  `json:"inference"`
	LoopConfig      Config              `json:"loop_config"`
	Tools           []inference.Tool    `json:"tools"`
	Messages        []inference.Message `json:"messages"`
	Responses       []ResponseEvidence  `json:"responses"`
	TokenUsage      TokenUsage          `json:"token_usage"`
	ToolCalls       []ToolCallEvidence  `json:"tool_calls"`
	Turns           int                 `json:"turns"`
	ToolCallCount   int                 `json:"tool_call_count"`
	Termination     string              `json:"termination"`
	Error           string              `json:"error,omitempty"`
	DurationSeconds float64             `json:"duration_seconds"`
	ContextOverflow bool                `json:"context_overflow,omitempty"`
	// ContinuedFrom and PrefixMessages are set when the run continued a
	// recorded conversation: Messages[:PrefixMessages] are that recording.
	ContinuedFrom  string `json:"continued_from,omitempty"`
	PrefixMessages int    `json:"prefix_messages,omitempty"`
	// Harness records the mechanism firings of the Harness condition; other
	// conditions omit it.
	Harness *MechanismEvidence `json:"harness,omitempty"`
}

// Prefix is a recorded conversation to continue and the record it came from.
type Prefix struct {
	Source   string
	Messages []inference.Message
}

func (u *TokenUsage) add(usage *inference.Usage) {
	if usage == nil {
		return
	}
	u.PromptTokens += usage.PromptTokens
	u.CompletionTokens += usage.CompletionTokens
	u.TotalTokens += usage.TotalTokens
	u.CachedTokens += usage.CachedTokens
	u.PeakContextTokens = max(u.PeakContextTokens, usage.PromptTokens+usage.CompletionTokens)
}

func (r *Result) finish(termination string, loopErr error) (Result, error) {
	r.Termination = termination
	if loopErr != nil {
		r.Error = loopErr.Error()
	}
	return *r, loopErr
}

func (r *Result) finishContext(ctxErr error) (Result, error) {
	termination := TerminationCancellation
	if errors.Is(ctxErr, context.DeadlineExceeded) {
		termination = TerminationTimeout
	}
	return r.finish(termination, ctxErr)
}
