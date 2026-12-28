package main

import (
	"bytes"
	"encoding/json"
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
	assert.Contains(t, output.String(), "mean over models (95% CI over scenarios, n=1): macro 1.000 [1.000, 1.000], full success rate 1.000 [1.000, 1.000]")
	data, err := os.ReadFile(filepath.Join(out, "model_mean.json"))
	require.NoError(t, err)
	var mean map[string]json.RawMessage
	require.NoError(t, json.Unmarshal(data, &mean))
	assert.JSONEq(t, "1", string(mean["macro"]))
	assert.Contains(t, mean, "macro_difference")
	for _, field := range []string{"macro_interval", "full_success_rate_interval"} {
		assert.JSONEq(t, `{"scenarios":1,"mean":1,"ci_low":1,"ci_high":1}`, string(mean[field]))
	}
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
	assert.Contains(t, output.String(), "run/prompt (95% CI over scenarios, n=1): macro 0.000 [0.000, 0.000], full success rate 0.000 [0.000, 0.000]")
	data, err := os.ReadFile(filepath.Join(out, "summary.json"))
	require.NoError(t, err)
	var summaries []map[string]json.RawMessage
	require.NoError(t, json.Unmarshal(data, &summaries))
	require.Len(t, summaries, 1)
	assert.JSONEq(t, "0", string(summaries[0]["full_success"]))
	assert.NotContains(t, summaries[0], "macro_difference")
	for _, field := range []string{"macro_interval", "full_success_rate_interval"} {
		assert.JSONEq(t, `{"scenarios":1,"mean":0,"ci_low":0,"ci_high":0}`, string(summaries[0][field]))
	}
}

func TestPrintIntervalsDistinguishesScenarioRateFromAttemptCount(t *testing.T) {
	var output bytes.Buffer
	printRunSummary(&output, analysis.Summarize("rag", []analysis.RunAttempt{
		{Scenario: "a", Score: 1, FullSuccess: true},
		{Scenario: "a", Score: 0.5},
		{Scenario: "b", Score: 0},
	}, nil), "")
	assert.Contains(t, output.String(), "full success 1/3")
	assert.Contains(t, output.String(), "rag (95% CI over scenarios, n=2): macro 0.375 [0.000, 0.750], full success rate 0.250 [0.000, 0.500]")

	output.Reset()
	printModelMean(&output, nil, analysis.MeanOverModels(nil, nil))
	assert.NotContains(t, output.String(), "CI over")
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
