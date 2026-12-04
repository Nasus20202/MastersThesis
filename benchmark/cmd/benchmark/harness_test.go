package main

import (
	"os"
	"path/filepath"
	"testing"

	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	benchmarkconfig "github.com/Nasus20202/MastersThesis/benchmark/cmd/internal/config"
	harnessagent "github.com/Nasus20202/MastersThesis/benchmark/internal/agent/harness"
	sandboxintegration "github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/sandbox"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/sandbox/docker"
)

func TestHarnessSandboxMountsTheGuardOnlyWhenBOrCIsOn(t *testing.T) {
	var mounted []docker.Mount
	deps := runnerDeps{newSandbox: func(_, _ string, mounts []docker.Mount) (sandboxintegration.Sandbox, error) {
		mounted = mounts
		return nil, nil
	}}

	factory, err := harnessSandboxFactory(deps, benchmarkconfig.HarnessAgentConfig{})
	require.NoError(t, err)
	assert.Nil(t, factory, "the ablation needs no guard")

	guarded := benchmarkconfig.HarnessAgentConfig{Mechanisms: benchmarkconfig.HarnessMechanismsConfig{ServerDryRun: true}}
	guarded.KubectlGuard = filepath.Join(t.TempDir(), "kubectl-guard")
	_, err = harnessSandboxFactory(deps, guarded)
	require.ErrorContains(t, err, "make benchmark-guard")

	require.NoError(t, os.WriteFile(guarded.KubectlGuard, []byte("guard"), 0o755))
	factory, err = harnessSandboxFactory(deps, guarded)
	require.NoError(t, err)
	_, err = factory("cluster", "/kubeconfig")
	require.NoError(t, err)
	assert.Equal(t, []docker.Mount{{Source: guarded.KubectlGuard, Target: harnessagent.GuardPath, ReadOnly: true}}, mounted)
}
