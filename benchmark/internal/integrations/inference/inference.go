// Package inference defines the chat-completion and embedding interfaces used
// by agents and retrieval.
package inference

import (
	"context"
	"errors"
)

var ErrContextOverflow = errors.New("request exceeds the model context")

type Client interface {
	Chat(context.Context, []Message, []Tool, Options) (Result, error)
}

type ChatClient interface {
	Client
	MetadataProvider
}

// SamplingReader is implemented by llama-server clients.
type SamplingReader interface {
	Sampling(context.Context) (Sampling, error)
}

type MetadataProvider interface {
	Metadata() Metadata
}

// Embedder returns one vector per text, in order.
type Embedder interface {
	Embed(context.Context, []string) ([][]float32, error)
}

type Options struct {
	Temperature *float64
	MaxTokens   *int
	Seed        *int
}

type Sampling struct {
	Temperature      float64 `json:"temperature"`
	TopK             int     `json:"top_k"`
	TopP             float64 `json:"top_p"`
	MinP             float64 `json:"min_p"`
	PresencePenalty  float64 `json:"presence_penalty"`
	FrequencyPenalty float64 `json:"frequency_penalty"`
	RepeatPenalty    float64 `json:"repeat_penalty"`
}
