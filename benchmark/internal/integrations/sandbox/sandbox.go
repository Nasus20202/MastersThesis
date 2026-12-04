// Package sandbox defines the container contracts used by orchestration and
// agent tools.
package sandbox

import (
	"context"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/command"
)

type Sandbox interface {
	Start(context.Context) error
	Stop(context.Context) error
}

type Executor interface {
	Exec(context.Context, command.Spec) (command.Result, error)
}

type ImageBuilder interface {
	Build(context.Context) error
}

// Factory creates a sandbox from a cluster name and kubeconfig path.
type Factory func(string, string) (Sandbox, error)
