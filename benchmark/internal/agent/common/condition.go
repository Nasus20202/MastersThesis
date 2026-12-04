package common

import (
	"context"
	"errors"
	"strings"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
)

// Condition is one benchmark condition: a tool loop started with an optional
// system prompt and a condition-specific rendering of the task.
type Condition struct {
	name         string
	loop         *Loop
	systemPrompt string
	formatTask   func(string) string
}

// NewCondition builds a condition. A blank systemPrompt sends only the user
// message; a nil formatTask sends the task unchanged.
func NewCondition(name string, client inference.Client, tools []Tool, config Config, systemPrompt string, formatTask func(string) string) (*Condition, error) {
	condition, err := NewHookedCondition(name, client, tools, config, systemPrompt, Hooks{})
	if err != nil {
		return nil, err
	}
	condition.formatTask = formatTask
	return condition, nil
}

// NewHookedCondition builds a condition whose loop runs hooks; it sends the
// task unchanged.
func NewHookedCondition(name string, client inference.Client, tools []Tool, config Config, systemPrompt string, hooks Hooks) (*Condition, error) {
	loop, err := NewLoop(client, tools, config)
	if err != nil {
		return nil, err
	}
	loop.hooks = hooks
	return &Condition{name: name, loop: loop, systemPrompt: systemPrompt}, nil
}

// Continue carries on from a recorded conversation that already holds the
// system prompt and the task, so the prefix is sent as it was recorded.
func (c *Condition) Continue(ctx context.Context, task string, prefix Prefix) (Result, error) {
	if c == nil || c.loop == nil {
		return Result{}, errors.New("agent is not initialized")
	}
	result, err := c.loop.Continue(ctx, task, prefix)
	result.Condition = c.name
	return result, err
}

func (c *Condition) Run(ctx context.Context, task string) (Result, error) {
	if c == nil || c.loop == nil {
		return Result{}, errors.New("agent is not initialized")
	}
	if strings.TrimSpace(task) == "" {
		return Result{}, errors.New("agent task is required")
	}
	content := task
	if c.formatTask != nil {
		content = c.formatTask(task)
	}
	var messages []inference.Message
	if strings.TrimSpace(c.systemPrompt) != "" {
		messages = append(messages, inference.Message{Role: "system", Content: c.systemPrompt})
	}
	messages = append(messages, inference.Message{Role: "user", Content: content})
	result, err := c.loop.run(ctx, task, messages)
	result.Condition = c.name
	return result, err
}
