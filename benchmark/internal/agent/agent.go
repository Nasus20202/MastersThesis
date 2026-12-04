// Package agent defines the Agent and Factory interfaces.
package agent

import (
	"context"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	sandboxintegration "github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/sandbox"
)

type Agent interface {
	Run(context.Context, string) (common.Result, error)
}

// Continuer is implemented by agents that can continue a recorded conversation
// in a fresh cluster (the continued-trajectories training variant, #25).
type Continuer interface {
	Continue(context.Context, string, common.Prefix) (common.Result, error)
}

type Factory func(sandboxintegration.Executor) (Agent, error)
