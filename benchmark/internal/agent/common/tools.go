package common

import (
	"context"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/command"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
)

type Tool interface {
	Definition() inference.Tool
	Execute(context.Context, inference.ToolCall) ToolResult
}

type ToolResult struct {
	Content string
	Details any
	Error   error
}

func Failed(err error, details any) ToolResult {
	return ToolResult{Content: err.Error(), Details: details, Error: err}
}

type Shell interface {
	Exec(context.Context, command.Spec) (command.Result, error)
}

type ToolCallEvidence struct {
	Call            inference.ToolCall `json:"call"`
	Content         string             `json:"content"`
	Details         any                `json:"details,omitempty"`
	DurationSeconds float64            `json:"duration_seconds"`
	Error           string             `json:"error,omitempty"`
}
