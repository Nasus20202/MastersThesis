// Package config defines and loads the benchmark CLI's YAML configuration:
// logging, agent, container and retrieval settings.
package config

import (
	"bytes"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"

	"github.com/goccy/go-yaml"
)

type Config struct {
	Logging    LoggingConfig    `yaml:"logging,omitempty"`
	Agents     AgentsConfig     `yaml:"agents,omitempty"`
	Containers ContainersConfig `yaml:"containers,omitempty"`
	Retrieval  RetrievalConfig  `yaml:"retrieval,omitempty"`
}

type RetrievalConfig struct {
	Mode     string `yaml:"mode,omitempty"`
	Chunking string `yaml:"chunking,omitempty"`
	TopK     *int   `yaml:"top_k,omitempty"`
	MaxBytes *int   `yaml:"max_bytes,omitempty"`
	IndexDir string `yaml:"index_dir,omitempty"`

	MaxChunkBytes    *int `yaml:"max_chunk_bytes,omitempty"`
	WindowOverlap    *int `yaml:"window_overlap,omitempty"`
	HybridCandidates *int `yaml:"hybrid_candidates,omitempty"`
	RRFK             *int `yaml:"rrf_k,omitempty"`
}

type ContainersConfig struct {
	CleanupTimeoutSeconds *float64 `yaml:"cleanup_timeout_seconds,omitempty"`

	Sandbox ContainerConfig `yaml:"sandbox,omitempty"`
	Setup   ContainerConfig `yaml:"setup,omitempty"`
}

type ContainerConfig struct {
	Image          string `yaml:"image,omitempty"`
	DockerfilePath string `yaml:"dockerfile,omitempty"`
	BuildContext   string `yaml:"context,omitempty"`
	Network        string `yaml:"network,omitempty"`
}

type LoggingConfig struct {
	Level  string `yaml:"level,omitempty"`
	Format string `yaml:"format,omitempty"`
	Color  string `yaml:"color,omitempty"`
}

type AgentsConfig struct {
	Loop    LoopConfig         `yaml:"loop,omitempty"`
	Prompt  PromptAgentConfig  `yaml:"prompt,omitempty"`
	Skill   SkillAgentConfig   `yaml:"skill,omitempty"`
	RAG     RAGAgentConfig     `yaml:"rag,omitempty"`
	Harness HarnessAgentConfig `yaml:"harness,omitempty"`
}

type LoopConfig struct {
	MaxTurns           *int     `yaml:"max_turns,omitempty"`
	MaxToolCalls       *int     `yaml:"max_tool_calls,omitempty"`
	ToolTimeoutSeconds *float64 `yaml:"tool_timeout_seconds,omitempty"`
	TimeoutSeconds     *float64 `yaml:"timeout_seconds,omitempty"`
	MaxTokens          *int     `yaml:"max_tokens,omitempty"`
	MaxOutputBytes     *int     `yaml:"max_output_bytes,omitempty"`
	FileTools          *bool    `yaml:"file_tools,omitempty"`
}

type PromptAgentConfig struct {
	SystemPromptFile string `yaml:"system_prompt_file,omitempty"`
}

type RAGAgentConfig struct {
	SystemPromptFile string `yaml:"system_prompt_file,omitempty"`
}

type HarnessAgentConfig struct {
	SystemPromptFile string                  `yaml:"system_prompt_file,omitempty"`
	SkillsDir        string                  `yaml:"skills_dir,omitempty"`
	Mechanisms       HarnessMechanismsConfig `yaml:"mechanisms,omitempty"`
	Limits           HarnessLimitsConfig     `yaml:"limits,omitempty"`
	// KubectlGuard is the kubectl-guard program that mechanisms B and C
	// mount into the sandbox (make benchmark-guard builds it).
	KubectlGuard string `yaml:"kubectl_guard,omitempty"`
}

// HarnessMechanismsConfig switches each Harness mechanism on (D-048). All off
// is the ablation without mechanisms.
type HarnessMechanismsConfig struct {
	CheckBeforeFinishing bool `yaml:"check_before_finishing,omitempty"`
	PatchSyntaxCheck     bool `yaml:"patch_syntax_check,omitempty"`
	ServerDryRun         bool `yaml:"server_dry_run,omitempty"`
	RolloutWait          bool `yaml:"rollout_wait,omitempty"`
	Inspect              bool `yaml:"inspect,omitempty"`
	LoopNotice           bool `yaml:"loop_notice,omitempty"`
}

// HarnessLimitsConfig holds the numeric settings of the mechanisms (D-067).
type HarnessLimitsConfig struct {
	CheckMaxFirings     int `yaml:"check_max_firings,omitempty"`
	CheckMaxBytes       int `yaml:"check_max_bytes,omitempty"`
	CheckMinAgeSeconds  int `yaml:"check_min_age_seconds,omitempty"`
	CheckTimeoutSeconds int `yaml:"check_timeout_seconds,omitempty"`
	LoopNoticeRepeats   int `yaml:"loop_notice_repeats,omitempty"`
}

type SkillAgentConfig struct {
	SystemPromptFile string `yaml:"system_prompt_file,omitempty"`
	SkillsDir        string `yaml:"skills_dir,omitempty"`
}

// Load reads benchmark-specific YAML configuration files in order. Later
// files override earlier files.
func Load(paths ...string) (Config, error) {
	values := make(map[string]any)
	for _, path := range paths {
		fileValues, err := read(path)
		if err != nil {
			return Config{}, err
		}
		merge(values, fileValues)
	}

	data, err := yaml.Marshal(values)
	if err != nil {
		return Config{}, fmt.Errorf("marshal merged config: %w", err)
	}
	decoder := yaml.NewDecoder(bytes.NewReader(data), yaml.DisallowUnknownField())
	var result Config
	if err := decoder.Decode(&result); err != nil {
		return Config{}, fmt.Errorf("invalid benchmark config: %s", yaml.FormatError(err, false, true))
	}
	return result, nil
}

func read(path string) (map[string]any, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("read benchmark config %q: %w", path, err)
	}

	decoder := yaml.NewDecoder(bytes.NewReader(data))
	values := make(map[string]any)
	if err := decoder.Decode(&values); err != nil {
		return nil, fmt.Errorf("invalid benchmark config %q: %s", path, yaml.FormatError(err, false, true))
	}
	var extraDocument any
	if err := decoder.Decode(&extraDocument); err == nil {
		return nil, fmt.Errorf("benchmark config %q must contain exactly one document", path)
	} else if !errors.Is(err, io.EOF) {
		return nil, fmt.Errorf("invalid benchmark config %q: %s", path, yaml.FormatError(err, false, true))
	}
	resolvePaths(values, path)
	return values, nil
}

func merge(destination, source map[string]any) {
	for key, value := range source {
		sourceMap, sourceIsMap := value.(map[string]any)
		destinationMap, destinationIsMap := destination[key].(map[string]any)
		if sourceIsMap && destinationIsMap {
			merge(destinationMap, sourceMap)
			continue
		}
		destination[key] = value
	}
}

// pathFields are the settings holding file system paths. A relative path is
// resolved against the directory of the config file that sets it.
var pathFields = [][]string{
	{"agents", "prompt", "system_prompt_file"},
	{"agents", "skill", "system_prompt_file"},
	{"agents", "skill", "skills_dir"},
	{"agents", "rag", "system_prompt_file"},
	{"agents", "harness", "system_prompt_file"},
	{"agents", "harness", "skills_dir"},
	{"agents", "harness", "kubectl_guard"},
	{"containers", "sandbox", "dockerfile"},
	{"containers", "sandbox", "context"},
	{"containers", "setup", "dockerfile"},
	{"containers", "setup", "context"},
	{"retrieval", "index_dir"},
}

func resolvePaths(values map[string]any, configPath string) {
	for _, field := range pathFields {
		section, ok := values, true
		for _, key := range field[:len(field)-1] {
			if section, ok = section[key].(map[string]any); !ok {
				break
			}
		}
		if !ok {
			continue
		}
		key := field[len(field)-1]
		if path, ok := section[key].(string); ok && path != "" && !filepath.IsAbs(path) {
			section[key] = filepath.Join(filepath.Dir(configPath), path)
		}
	}
}
