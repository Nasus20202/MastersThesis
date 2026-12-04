package main

import (
	"bytes"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/orchestration"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/results"
)

func TestMergePrintsTheIDOfTheMergedRun(t *testing.T) {
	t.Chdir(t.TempDir())
	started := time.Date(2026, time.December, 5, 10, 0, 0, 0, time.UTC)
	for index, runID := range []string{"run-a", "run-b"} {
		scenario := []string{"scenario-a", "scenario-b"}[index]
		store, err := results.New(resultsDir, results.RunMetadata{RunID: runID, StartedAt: started, Agents: []string{"prompt"}, Parallelism: 1, RepeatCount: 1, Scenarios: []string{scenario}})
		require.NoError(t, err)
		require.NoError(t, store.WriteAttempt(1, "prompt", orchestration.RunResult{ScenarioID: scenario, Grading: orchestration.GradingResult{Score: 1, FullSuccess: true}}))
		require.NoError(t, store.Finalize(started.Add(time.Hour)))
	}

	var output bytes.Buffer
	require.NoError(t, run(t.Context(), []string{"--merge", "run-a", "--merge", "run-b"}, &output, io.Discard))

	merged := strings.TrimSpace(output.String())
	snapshot, err := results.LoadRun(resultsDir, merged)
	require.NoError(t, err)
	assert.Len(t, snapshot.Attempts, 2)
	assert.Error(t, run(t.Context(), []string{"--merge", "run-a", "--merge", "missing"}, io.Discard, io.Discard))
}

func TestSamplingIsReadFromTheLlamaServer(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		assert.Equal(t, "/props", r.URL.Path)
		_, _ = w.Write([]byte(`{"default_generation_settings":{"params":{"temperature":1,"top_p":0.95,"top_k":64}}}`))
	}))
	defer server.Close()
	t.Setenv("INFERENCE_PROVIDER", "llama")
	t.Setenv("LLAMA_MODEL_NAME", "gemma")
	t.Setenv("LLAMA_BASE_URL", server.URL)

	sampling, err := readSampling(t.Context())

	require.NoError(t, err)
	assert.Equal(t, "gemma", sampling.Model)
	assert.InDelta(t, 0.95, sampling.Sampling.TopP, 1e-9)
	assert.Equal(t, 64, sampling.Sampling.TopK)
}

func TestSamplingFailsEarlyWhenTheServerIsDown(t *testing.T) {
	t.Setenv("INFERENCE_PROVIDER", "llama")
	t.Setenv("LLAMA_MODEL_NAME", "gemma")
	t.Setenv("LLAMA_BASE_URL", "http://127.0.0.1:9")

	_, err := readSampling(t.Context())
	assert.ErrorContains(t, err, "start the server with make llama-start")

	t.Setenv("INFERENCE_PROVIDER", "other")
	_, err = readSampling(t.Context())
	assert.ErrorContains(t, err, "INFERENCE_PROVIDER")
}

func TestLogColorFollowsTheSettingThenNoColor(t *testing.T) {
	t.Setenv("NO_COLOR", "")
	assert.True(t, logColor(io.Discard, "always"))
	assert.False(t, logColor(io.Discard, "never"))
	assert.False(t, logColor(io.Discard, "auto"))
	t.Setenv("NO_COLOR", "1")
	assert.False(t, logColor(io.Discard, "auto"))
}
