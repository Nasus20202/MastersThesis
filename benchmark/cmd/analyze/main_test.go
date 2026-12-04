package main

import (
	"bytes"
	"flag"
	"os"
	"path/filepath"
	"slices"
	"testing"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/analysis"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/orchestration"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/results"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"
)

// runResults writes one run with a scored rag and prompt attempt of one
// scenario, and returns the root holding results/ and scenarios/.
func runResults(t *testing.T) string {
	t.Helper()
	root := t.TempDir()
	scenarios := filepath.Join(root, "scenarios", "networking", "svc")
	require.NoError(t, os.MkdirAll(scenarios, 0o750))
	scenario := "id: svc\ntitle: Service\ntask: Fix it.\nsources: [{path: docs/service.md}]\n" +
		"prepare: [{program: prepare}]\nverify_clean: [{program: check}]\ngrading: [{id: ready, weight: 1, check: {program: check}}]\n"
	require.NoError(t, os.WriteFile(filepath.Join(scenarios, "scenario.yaml"), []byte(scenario), 0o600))
	store, err := results.New(filepath.Join(root, "results"), results.RunMetadata{RunID: "run", Agents: []string{"rag", "prompt"}, Parallelism: 1, RepeatCount: 1, Scenarios: []string{"svc"}})
	require.NoError(t, err)
	search := common.ToolCallEvidence{
		Call:    inference.ToolCall{Name: "search_docs"},
		Details: map[string]any{"query": "service port", "hits": []any{map[string]any{"rank": 1, "chunk": map[string]any{"path": "docs/service.md"}}}},
	}
	for condition, score := range map[string]float64{"rag": 1, "prompt": 0} {
		agent := &common.Result{Termination: "completed"}
		if condition == "rag" {
			agent.ToolCalls = []common.ToolCallEvidence{search}
		}
		require.NoError(t, store.WriteAttempt(1, condition, orchestration.RunResult{ScenarioID: "svc", Condition: condition, Agent: agent, Grading: orchestration.GradingResult{Score: score, FullSuccess: score == 1}}))
	}
	return root
}

func TestRunScoresSearchesAgainstReference(t *testing.T) {
	root := runResults(t)

	var output bytes.Buffer
	err := run([]string{"--results", filepath.Join(root, "results"), "--scenarios", filepath.Join(root, "scenarios"), "--condition", "run/rag", "--reference", "run/prompt"}, &output, &bytes.Buffer{})

	require.NoError(t, err)
	assert.Contains(t, output.String(), "run/rag: 1 attempts, macro 1.000, full success 1/1")
	assert.Contains(t, output.String(), "source in top k: 1/1 searches, 1/1 attempts")
	assert.Regexp(t, `source retrieved\s+1\s+1\s+1\.000\s+1/1\s+0\.000\s+0/1`, output.String())

	err = run([]string{"--results", filepath.Join(root, "results"), "--scenarios", filepath.Join(root, "scenarios")}, &output, &bytes.Buffer{})
	assert.EqualError(t, err, "--condition is required")
}

func TestRunByModelReportsTheMeanOverModelsAndWritesTheAnalysis(t *testing.T) {
	root := runResults(t)
	out := filepath.Join(root, "analysis")

	var output bytes.Buffer
	err := run([]string{"--results", filepath.Join(root, "results"), "--scenarios", filepath.Join(root, "scenarios"),
		"--condition", "run/rag", "--reference", "run/prompt", "--by-model", "--out", out}, &output, &bytes.Buffer{})

	require.NoError(t, err)
	assert.Contains(t, output.String(), "unknown model: 1 attempts, macro 1.000")
	assert.Regexp(t, `mean over 1 models\s+1\.000\s+0\.000`, output.String())
	for _, file := range []string{"attempts.jsonl", "summary.json"} {
		assert.FileExists(t, filepath.Join(out, file))
	}
}

func TestRunWithoutReferenceWritesTheAnalysisOfOneCondition(t *testing.T) {
	root := runResults(t)
	out := filepath.Join(root, "analysis")

	var output bytes.Buffer
	err := run([]string{"--results", filepath.Join(root, "results"), "--scenarios", filepath.Join(root, "scenarios"),
		"--condition", "run/prompt", "--out", out}, &output, &bytes.Buffer{})

	require.NoError(t, err)
	assert.Regexp(t, `scenario\s+score\s+full\s+searched\s+searches\s+source found\s+reference`, output.String())
	assert.FileExists(t, filepath.Join(out, "summary.json"))
}

func TestRunRejectsWhatItCannotAnalyze(t *testing.T) {
	root := runResults(t)
	base := []string{"--results", filepath.Join(root, "results"), "--scenarios", filepath.Join(root, "scenarios")}
	cases := map[string][]string{
		`"run-rag" is not RUN_ID/CONDITION`: {"--condition", "run-rag"},
		"run run has no skill attempts":     {"--condition", "run/skill"},
		"unexpected arguments":              {"--condition", "run/rag", "extra"},
		"no such file":                      {"--condition", "run/rag", "--subset", filepath.Join(root, "missing.txt")},
	}
	for message, args := range cases {
		assert.ErrorContains(t, run(append(slices.Clone(base), args...), &bytes.Buffer{}, &bytes.Buffer{}), message)
	}
	assert.Error(t, run([]string{"--condition", "run/rag", "--scenarios", filepath.Join(root, "missing")}, &bytes.Buffer{}, &bytes.Buffer{}))
	assert.ErrorContains(t, run(append(slices.Clone(base), "--condition", "run/rag", "--reference", "other/prompt"), &bytes.Buffer{}, &bytes.Buffer{}), "other")
}

func TestHelpListsTheOptions(t *testing.T) {
	var log bytes.Buffer
	assert.ErrorIs(t, run([]string{"-h"}, &bytes.Buffer{}, &log), flag.ErrHelp)
	assert.Contains(t, log.String(), "Options:")
}

func TestDifferenceColumnsShowADashWithoutAReference(t *testing.T) {
	difference, interval := differenceColumns(nil)
	assert.Equal(t, [2]string{"-", "-"}, [2]string{difference, interval})
	difference, interval = differenceColumns(&analysis.Difference{Mean: 0.25, Low: -0.1, High: 0.5})
	assert.Equal(t, [2]string{"+0.250", "[-0.100, +0.500]"}, [2]string{difference, interval})
}
