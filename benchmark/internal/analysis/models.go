package analysis

import (
	"path/filepath"
	"slices"
	"strings"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/jsonfile"
)

// ModelMean.Macro weights model macros equally. Intervals average the models
// available for each scenario before resampling scenarios. Differences use
// only models that ran that scenario in both conditions.
type ModelMean struct {
	Models                  []string           `json:"models"`
	Macro                   float64            `json:"macro"`
	MacroInterval           *Interval          `json:"macro_interval,omitempty"`
	FullSuccessRateInterval *Interval          `json:"full_success_rate_interval,omitempty"`
	ReferenceMacro          *float64           `json:"reference_macro,omitempty"`
	ReferenceMacros         map[string]float64 `json:"reference_macros,omitempty"`
	Difference              *Difference        `json:"macro_difference,omitempty"`
}

// ByModel splits attempts by the model that ran them, in model order.
// Attempts whose agent never ran (scenario setup failed) record no model and
// are left out; NotRun counts them.
func ByModel(attempts []RunAttempt) ([]string, map[string][]RunAttempt) {
	groups := map[string][]RunAttempt{}
	for _, attempt := range attempts {
		if notRun(attempt) {
			continue
		}
		groups[attempt.Model] = append(groups[attempt.Model], attempt)
	}
	models := make([]string, 0, len(groups))
	for model := range groups {
		models = append(models, model)
	}
	slices.Sort(models)
	return models, groups
}

// BaseModel is the model a LoRA adapter was trained on: the served name
// without its -lora-DATA suffix.
func BaseModel(name string) string {
	base, _, _ := strings.Cut(name, "-lora-")
	return base
}

func NotRun(attempts []RunAttempt) int {
	count := 0
	for _, attempt := range attempts {
		if notRun(attempt) {
			count++
		}
	}
	return count
}

func notRun(attempt RunAttempt) bool {
	return !attempt.AgentRan && attempt.Model == ""
}

// MeanOverModels averages the condition's per-model macro scores and, when
// reference attempts exist, the reference's and the paired difference.
func MeanOverModels(attempts, reference []RunAttempt) ModelMean {
	models, groups := ByModel(attempts)
	_, referenceGroups := ByModel(reference)
	result := ModelMean{Models: models, ReferenceMacros: map[string]float64{}}
	var referenceTotal float64
	referenceModels := 0
	scores := map[string][]float64{}
	rates := map[string][]float64{}
	differences := map[string][]float64{}
	for _, model := range models {
		rows := scenarioUsage(groups[model], referenceGroups[model])
		var total float64
		for _, row := range rows {
			total += row.MeanScore
			scores[row.Scenario] = append(scores[row.Scenario], row.MeanScore)
			rates[row.Scenario] = append(rates[row.Scenario], row.fullSuccessRate())
			if row.ReferenceScore != nil {
				differences[row.Scenario] = append(differences[row.Scenario], row.MeanScore-*row.ReferenceScore)
			}
		}
		result.Macro += total / float64(len(rows))
		if len(referenceGroups[model]) == 0 {
			continue
		}
		referenceMacro, _, _ := outcome(referenceGroups[model])
		result.ReferenceMacros[model] = referenceMacro
		referenceTotal += referenceMacro
		referenceModels++
	}
	if len(models) > 0 {
		result.Macro /= float64(len(models))
	}
	if referenceModels > 0 {
		mean := referenceTotal / float64(referenceModels)
		result.ReferenceMacro = &mean
	}
	result.MacroInterval = modelInterval(scores)
	result.FullSuccessRateInterval = modelInterval(rates)
	result.Difference = modelInterval(differences)
	return result
}

func modelInterval(byScenario map[string][]float64) *Interval {
	values := make([]float64, 0, len(byScenario))
	for _, perModel := range byScenario {
		values = append(values, mean(perModel))
	}
	return scenarioInterval(values)
}

func WriteModelMean(dir string, mean ModelMean) error {
	return jsonfile.Write(filepath.Join(dir, "model_mean.json"), mean)
}
