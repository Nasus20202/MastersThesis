// Package agent turns the CLI's agent names into agent factories.
package agent

import (
	"errors"
	"fmt"
	"io/fs"
	"maps"
	"os"
	"slices"
	"strings"
	"time"

	benchmarkconfig "github.com/Nasus20202/MastersThesis/benchmark/cmd/internal/config"
	"github.com/Nasus20202/MastersThesis/benchmark/cmd/internal/inferenceenv"
	rootagent "github.com/Nasus20202/MastersThesis/benchmark/internal/agent"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/baseline"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	harnessagent "github.com/Nasus20202/MastersThesis/benchmark/internal/agent/harness"
	promptagent "github.com/Nasus20202/MastersThesis/benchmark/internal/agent/prompt"
	ragagent "github.com/Nasus20202/MastersThesis/benchmark/internal/agent/rag"
	skillagent "github.com/Nasus20202/MastersThesis/benchmark/internal/agent/skill"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
	sandboxintegration "github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/sandbox"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/results"
)

type Name string

const (
	All      Name = "all"
	Baseline Name = "baseline"
	Prompt   Name = "prompt"
	Skill    Name = "skill"
	RAG      Name = "rag"
	Harness  Name = "harness"
)

var allAgents = []Name{Baseline, Prompt, Skill, RAG, Harness}

func NeedsSearch(name Name) bool { return name == RAG || name == Harness }

// Select parses repeated or comma-separated agent names; none selects all.
func Select(values ...string) ([]Name, error) {
	if len(values) == 0 {
		return slices.Clone(allAgents), nil
	}
	items := strings.Split(strings.Join(values, ","), ",")
	selected := make([]Name, 0, len(items))
	for _, item := range items {
		name := Name(strings.ToLower(strings.TrimSpace(item)))
		switch {
		case name == "":
			return nil, errors.New("agent must not be blank")
		case name == All:
			if len(items) != 1 {
				return nil, errors.New("agent all cannot be combined with other agents")
			}
			return slices.Clone(allAgents), nil
		case !slices.Contains(allAgents, name):
			return nil, fmt.Errorf("unsupported agent %q; expected all, baseline, prompt, skill, rag, or harness", item)
		case slices.Contains(selected, name):
			return nil, fmt.Errorf("agent %q was selected more than once", name)
		}
		selected = append(selected, name)
	}
	return selected, nil
}

// NewFactory builds one agent's factory; search is needed only if NeedsSearch.
func NewFactory(name Name, benchmarkConfig benchmarkconfig.Config, search *ragagent.Search) (rootagent.Factory, error) {
	loopConfig, err := configuredLoopConfig(benchmarkConfig.Agents.Loop)
	if err != nil {
		return nil, err
	}
	var newAgent func(inference.Client, sandboxintegration.Executor) (rootagent.Agent, error)
	switch name {
	case Baseline:
		newAgent = func(client inference.Client, shell sandboxintegration.Executor) (rootagent.Agent, error) {
			return baseline.New(client, shell, loopConfig)
		}
	case Prompt:
		systemPrompt, err := readSystemPrompt(benchmarkConfig.Agents.Prompt.SystemPromptFile)
		if err != nil {
			return nil, err
		}
		newAgent = func(client inference.Client, shell sandboxintegration.Executor) (rootagent.Agent, error) {
			return promptagent.New(client, shell, loopConfig, systemPrompt)
		}
	case Skill:
		systemPrompt, err := readSystemPrompt(benchmarkConfig.Agents.Skill.SystemPromptFile)
		if err != nil {
			return nil, err
		}
		var files fs.FS
		if dir := strings.TrimSpace(benchmarkConfig.Agents.Skill.SkillsDir); dir != "" {
			files = os.DirFS(dir)
		}
		newAgent = func(client inference.Client, shell sandboxintegration.Executor) (rootagent.Agent, error) {
			return skillagent.New(client, shell, loopConfig, systemPrompt, files)
		}
	case RAG:
		if search == nil {
			return nil, errors.New("rag agent requires an opened retrieval index")
		}
		systemPrompt, err := readSystemPrompt(benchmarkConfig.Agents.RAG.SystemPromptFile)
		if err != nil {
			return nil, err
		}
		newAgent = func(client inference.Client, shell sandboxintegration.Executor) (rootagent.Agent, error) {
			return ragagent.New(client, shell, loopConfig, systemPrompt, search)
		}
	case Harness:
		if search == nil {
			return nil, errors.New("harness agent requires an opened retrieval index")
		}
		mechanisms, err := harnessMechanisms(benchmarkConfig.Agents.Harness)
		if err != nil {
			return nil, err
		}
		systemPrompt, err := readSystemPrompt(benchmarkConfig.Agents.Harness.SystemPromptFile)
		if err != nil {
			return nil, err
		}
		var files fs.FS
		if dir := strings.TrimSpace(benchmarkConfig.Agents.Harness.SkillsDir); dir != "" {
			files = os.DirFS(dir)
		}
		newAgent = func(client inference.Client, shell sandboxintegration.Executor) (rootagent.Agent, error) {
			return harnessagent.New(client, shell, loopConfig, systemPrompt, files, search, mechanisms)
		}
	default:
		return nil, fmt.Errorf("unsupported agent %q", name)
	}
	inferenceClient, err := inferenceenv.NewChatClient()
	if err != nil {
		return nil, err
	}
	return func(shell sandboxintegration.Executor) (rootagent.Agent, error) {
		return newAgent(inferenceClient, shell)
	}, nil
}

// LoopProvenance resolves the effective loop limits for run metadata and resume validation.
func LoopProvenance(values benchmarkconfig.LoopConfig) (results.LoopProvenance, error) {
	cfg, err := configuredLoopConfig(values)
	if err != nil {
		return results.LoopProvenance{}, err
	}
	maxTokens := 0
	if cfg.MaxTokens != nil {
		maxTokens = *cfg.MaxTokens
	}
	return results.LoopProvenance{
		MaxTurns:           cfg.MaxTurns,
		MaxToolCalls:       cfg.MaxToolCalls,
		ToolTimeoutSeconds: cfg.ToolTimeoutSeconds,
		TimeoutSeconds:     cfg.TimeoutSeconds,
		MaxTokens:          maxTokens,
		MaxOutputBytes:     cfg.MaxOutputBytes,
		FileTools:          cfg.FileTools,
	}, nil
}

func configuredLoopConfig(values benchmarkconfig.LoopConfig) (common.Config, error) {
	result := common.DefaultConfig()
	if values.MaxTurns != nil {
		if *values.MaxTurns < 1 {
			return common.Config{}, errors.New("agents.loop.max_turns must be at least 1")
		}
		result.MaxTurns = *values.MaxTurns
	}
	if values.MaxToolCalls != nil {
		if *values.MaxToolCalls < 1 {
			return common.Config{}, errors.New("agents.loop.max_tool_calls must be at least 1")
		}
		result.MaxToolCalls = *values.MaxToolCalls
	}
	if values.ToolTimeoutSeconds != nil {
		if *values.ToolTimeoutSeconds <= 0 {
			return common.Config{}, errors.New("agents.loop.tool_timeout_seconds must be greater than 0")
		}
		result.ToolTimeoutSeconds = *values.ToolTimeoutSeconds
	}
	if values.TimeoutSeconds != nil {
		if *values.TimeoutSeconds <= 0 {
			return common.Config{}, errors.New("agents.loop.timeout_seconds must be greater than 0")
		}
		result.TimeoutSeconds = *values.TimeoutSeconds
	}
	if values.MaxTokens != nil {
		if *values.MaxTokens < 1 {
			return common.Config{}, errors.New("agents.loop.max_tokens must be at least 1")
		}
		result.MaxTokens = values.MaxTokens
	}
	if values.MaxOutputBytes != nil {
		if *values.MaxOutputBytes < 1 {
			return common.Config{}, errors.New("agents.loop.max_output_bytes must be at least 1")
		}
		result.MaxOutputBytes = *values.MaxOutputBytes
	}
	if values.FileTools != nil {
		result.FileTools = *values.FileTools
	}
	return result, nil
}

// harnessMechanisms requires every limit of a switched-on mechanism.
func harnessMechanisms(values benchmarkconfig.HarnessAgentConfig) (harnessagent.Mechanisms, error) {
	on, limits := values.Mechanisms, values.Limits
	mechanisms := harnessagent.Mechanisms{
		CheckBeforeFinishing: on.CheckBeforeFinishing,
		PatchSyntaxCheck:     on.PatchSyntaxCheck,
		ServerDryRun:         on.ServerDryRun,
		RolloutWait:          on.RolloutWait,
		Inspect:              on.Inspect,
		LoopNotice:           on.LoopNotice,
		DisableSkills:        values.Skills != nil && !*values.Skills,
		Check: harnessagent.CheckLimits{
			MaxFirings: limits.CheckMaxFirings,
			MaxBytes:   limits.CheckMaxBytes,
			MinAge:     time.Duration(limits.CheckMinAgeSeconds) * time.Second,
			Timeout:    time.Duration(limits.CheckTimeoutSeconds) * time.Second,
		},
		LoopRepeats: limits.LoopNoticeRepeats,
	}
	required := map[string]int{}
	if on.CheckBeforeFinishing {
		required["check_max_firings"] = limits.CheckMaxFirings
		required["check_max_bytes"] = limits.CheckMaxBytes
		required["check_min_age_seconds"] = limits.CheckMinAgeSeconds
		required["check_timeout_seconds"] = limits.CheckTimeoutSeconds
	}
	if on.LoopNotice {
		required["loop_notice_repeats"] = limits.LoopNoticeRepeats
	}
	for _, name := range slices.Sorted(maps.Keys(required)) {
		if required[name] < 1 {
			return harnessagent.Mechanisms{}, fmt.Errorf("agents.harness.limits.%s must be at least 1", name)
		}
	}
	return mechanisms, nil
}

// readSystemPrompt returns "" for an empty path, which selects the embedded prompt.
func readSystemPrompt(path string) (string, error) {
	path = strings.TrimSpace(path)
	if path == "" {
		return "", nil
	}
	data, err := os.ReadFile(path)
	if err != nil {
		return "", fmt.Errorf("read system prompt %q: %w", path, err)
	}
	if strings.TrimSpace(string(data)) == "" {
		return "", fmt.Errorf("system prompt file %q must not be blank", path)
	}
	return string(data), nil
}
