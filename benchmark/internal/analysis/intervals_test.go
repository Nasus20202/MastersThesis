package analysis

import (
	"slices"
	"testing"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/retrieval/evaluation"
	"github.com/stretchr/testify/assert"
)

func TestConditionIntervalsWeightScenariosEqually(t *testing.T) {
	attempts := []RunAttempt{
		{Scenario: "a", Score: 1, FullSuccess: true},
		{Scenario: "a", Score: 0.5},
		{Scenario: "b", Score: 0.25},
	}
	reference := []RunAttempt{{Scenario: "a", Score: 0}}

	summary := Summarize("prompt", attempts, reference)

	assert.Equal(t, &Interval{Scenarios: 2, Mean: 0.5, Low: 0.25, High: 0.75}, summary.MacroInterval)
	assert.Equal(t, &Interval{Scenarios: 2, Mean: 0.25, Low: 0, High: 0.5}, summary.FullSuccessRateInterval)
	assert.Equal(t, 1, summary.FullSuccess)
	assert.Equal(t, &Difference{Scenarios: 1, Mean: 0.75, Low: 0.75, High: 0.75}, summary.MacroDifference)
}

func TestSingleScenarioResamplesTheMeanOfRepeats(t *testing.T) {
	attempts := []RunAttempt{
		{Model: "m", Scenario: "a", Score: 1, FullSuccess: true},
		{Model: "m", Scenario: "a", Score: 0.2},
		{Model: "m", Scenario: "a", Score: 0.1},
		{Model: "m", Scenario: "a", Score: 0.1},
	}

	summary := Summarize("prompt", attempts, nil)
	slices.Reverse(attempts)
	models := MeanOverModels(attempts, nil)

	assert.Equal(t, &Interval{Scenarios: 1, Mean: 0.35, Low: 0.35, High: 0.35}, summary.MacroInterval)
	assert.Equal(t, &Interval{Scenarios: 1, Mean: 0.25, Low: 0.25, High: 0.25}, summary.FullSuccessRateInterval)
	assert.Equal(t, summary.MacroInterval, models.MacroInterval)
	assert.Equal(t, summary.FullSuccessRateInterval, models.FullSuccessRateInterval)
}

func TestModelIntervalsUseAvailableModelsPerScenario(t *testing.T) {
	models := MeanOverModels([]RunAttempt{
		{Model: "m1", Scenario: "a", Score: 1, FullSuccess: true},
		{Model: "m2", Scenario: "a", Score: 0},
		{Model: "m2", Scenario: "b", Score: 0},
	}, nil)

	assert.Equal(t, 0.5, models.Macro)
	want := &Interval{Scenarios: 2, Mean: 0.25, Low: 0, High: 0.5}
	assert.Equal(t, want, models.MacroInterval)
	assert.Equal(t, want, models.FullSuccessRateInterval)
}

func TestModelIntervalsAverageModelsWithinEachScenario(t *testing.T) {
	attempts := []RunAttempt{
		{Model: "m1", Scenario: "a", Score: 1, FullSuccess: true},
		{Model: "m1", Scenario: "a", Score: 0},
		{Model: "m2", Scenario: "a", Score: 1, FullSuccess: true},
		{Model: "m3", Scenario: "a", Score: 0.5},
		{Model: "m4", Scenario: "a", Score: 1, FullSuccess: true},
		{Model: "m1", Scenario: "b", Score: 0},
		{Model: "m2", Scenario: "b", Score: 0.5},
		{Model: "m3", Scenario: "b", Score: 0.5},
		{Model: "m4", Scenario: "b", Score: 0},
		{Scenario: "setup-failed"},
	}
	reference := []RunAttempt{{Model: "m1", Scenario: "b", Score: 1}}

	models := MeanOverModels(attempts, reference)

	assert.Equal(t, &Interval{Scenarios: 2, Mean: 0.5, Low: 0.25, High: 0.75}, models.MacroInterval)
	assert.Equal(t, &Interval{Scenarios: 2, Mean: 0.3125, Low: 0, High: 0.625}, models.FullSuccessRateInterval)
	assert.Equal(t, &Difference{Scenarios: 1, Mean: -1, Low: -1, High: -1}, models.Difference)
}

func TestConditionIntervalsUseSeededBootstrapRegardlessOfInputOrder(t *testing.T) {
	var attempts []RunAttempt
	var scores, rates []float64
	for i, id := range []string{"h", "c", "f", "b", "e", "d", "g", "a"} {
		for repeat := range 8 {
			success := repeat < i
			score := 0.25
			if success {
				score = 1
			}
			attempts = append(attempts, RunAttempt{Model: "m", Scenario: id, Score: score, FullSuccess: success})
		}
		rate := float64(i) / 8
		rates = append(rates, rate)
		scores = append(scores, 0.25+0.75*rate)
	}
	scoreLow, scoreHigh := evaluation.BootstrapInterval(scores)
	rateLow, rateHigh := evaluation.BootstrapInterval(rates)
	for range 4 {
		slices.Reverse(attempts)
		summary := Summarize("prompt", attempts, nil)
		models := MeanOverModels(attempts, nil)
		assert.Equal(t, &Interval{Scenarios: 8, Mean: 0.578125, Low: scoreLow, High: scoreHigh}, summary.MacroInterval)
		assert.Equal(t, &Interval{Scenarios: 8, Mean: 0.4375, Low: rateLow, High: rateHigh}, summary.FullSuccessRateInterval)
		assert.Equal(t, summary.MacroInterval, models.MacroInterval)
		assert.Equal(t, summary.FullSuccessRateInterval, models.FullSuccessRateInterval)
	}
}

func TestNoIntervalsWithoutAttempts(t *testing.T) {
	reference := []RunAttempt{{Model: "m", Scenario: "a", Score: 1}}
	summary := Summarize("empty", nil, reference)
	models := MeanOverModels(nil, reference)

	assert.Nil(t, summary.MacroInterval)
	assert.Nil(t, summary.FullSuccessRateInterval)
	assert.Nil(t, models.MacroInterval)
	assert.Nil(t, models.FullSuccessRateInterval)
}
