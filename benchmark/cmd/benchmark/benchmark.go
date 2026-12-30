package main

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"time"

	commandagent "github.com/Nasus20202/MastersThesis/benchmark/cmd/benchmark/agent"
	benchmarkconfig "github.com/Nasus20202/MastersThesis/benchmark/cmd/internal/config"
	"github.com/Nasus20202/MastersThesis/benchmark/cmd/internal/inferenceenv"
	"github.com/Nasus20202/MastersThesis/benchmark/cmd/internal/llamaenv"
	rootagent "github.com/Nasus20202/MastersThesis/benchmark/internal/agent"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	harnessagent "github.com/Nasus20202/MastersThesis/benchmark/internal/agent/harness"
	ragagent "github.com/Nasus20202/MastersThesis/benchmark/internal/agent/rag"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/command"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/executor"
	clusterintegration "github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/cluster"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/cluster/kind"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
	sandboxintegration "github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/sandbox"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/sandbox/docker"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/orchestration"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/results"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/scenario"
)

const (
	sandboxNameSuffix  = "-sandbox"
	setupNameSuffix    = "-setup"
	networkSuffix      = "-network"
	controlPlaneSuffix = "-control-plane"
)

func runBenchmark(ctx context.Context, options runOptions, inputs []string, agentNames []commandagent.Name, resumeID string) error {
	definitions, err := scenario.LoadInputs(inputs)
	if err != nil {
		return err
	}
	definitions = scenario.FilterByTags(definitions, options.tags)
	if len(definitions) == 0 {
		return fmt.Errorf("no scenarios match tag filter %q", options.tags.String())
	}
	if len(agentNames) == 0 {
		return errors.New("benchmark requires at least one agent")
	}
	llamaParallelism, err := llamaenv.Parallelism()
	if err != nil {
		return err
	}
	agentSlots := make(chan struct{}, llamaParallelism)
	repeat := options.repeat
	totalTasks := len(definitions) * repeat * len(agentNames)

	deps, err := newRunnerDeps(options.config.Containers)
	if err != nil {
		return err
	}
	if slices.Contains(agentNames, commandagent.Harness) {
		if deps.harnessSandboxFactory, err = harnessSandboxFactory(deps, options.config.Agents.Harness); err != nil {
			return err
		}
	}
	if len(options.continueFroms) > 0 {
		for _, definition := range definitions {
			if _, ok := options.continueFroms[definition.ID]; !ok {
				return fmt.Errorf("no --continue-from record for scenario %q", definition.ID)
			}
		}
	}
	sampling, err := readSampling(ctx)
	if err != nil {
		return err
	}
	var search *ragagent.Search
	var retrievalProvenance *results.RetrievalProvenance
	if slices.ContainsFunc(agentNames, commandagent.NeedsSearch) {
		var provenance results.RetrievalProvenance
		search, provenance, err = commandagent.OpenSearch(ctx, options.config.Retrieval)
		if err != nil {
			return err
		}
		defer search.Index.Close()
		retrievalProvenance = &provenance
	}
	loopProvenance, err := commandagent.LoopProvenance(options.config.Agents.Loop)
	if err != nil {
		return err
	}
	agentFactories := make(map[commandagent.Name]rootagent.Factory, len(agentNames))
	for _, agentName := range agentNames {
		agentFactory, err := commandagent.NewFactory(agentName, options.config, search)
		if err != nil {
			return err
		}
		agentFactories[agentName] = agentFactory
	}

	var store *results.Store
	if resumeID != "" {
		store, err = results.Resume(resultsDir, resumeID)
		if err == nil {
			err = validateResumeMetadata(store.Metadata(), agentNames, repeat, scenarioIDs(definitions), retrievalProvenance, sampling, &loopProvenance)
		}
	} else {
		store, err = startRun(ctx, results.RunMetadata{
			RunType:          results.RunTypeBenchmark,
			ExpectedAttempts: totalTasks,
			Agents:           agentNamesToStrings(agentNames),
			Parallelism:      options.parallel,
			RepeatCount:      repeat,
			Scenarios:        scenarioIDs(definitions),
			TagSelector:      options.tags.String(),
			Retrieval:        retrievalProvenance,
			Sampling:         sampling,
			Loop:             &loopProvenance,
		})
	}
	if err != nil {
		return err
	}
	metadata := store.Metadata()
	logger := slog.Default()
	logger.Info("benchmark runner started",
		"run_id", metadata.RunID,
		"agents", metadata.Agents,
		"scenarios", len(definitions),
		"parallelism", options.parallel,
		"repeat_count", repeat,
		"total_tasks", totalTasks,
	)

	tasks := make([]executor.Task, 0, totalTasks)
	for _, agentName := range agentNames {
		agentFactory := agentFactories[agentName]
		for attempt := 1; attempt <= repeat; attempt++ {
			for _, definition := range definitions {
				if store.HasAttempt(attempt, definition.ID, string(agentName)) {
					continue
				}
				taskDeps := deps
				if agentName == commandagent.Harness && deps.harnessSandboxFactory != nil {
					taskDeps.sandboxFactory = deps.harnessSandboxFactory
				}
				if prefix, ok := options.continueFroms[definition.ID]; ok {
					taskDeps.prefix = prefix
				}
				tasks = append(tasks, executor.Task{
					ScenarioID: definition.ID,
					Agent:      string(agentName),
					Attempt:    attempt,
					Run: func(ctx context.Context) (orchestration.RunResult, error) {
						return newOrchestrationRunner(taskDeps, definition, agentName, agentFactory, agentSlots).Run(ctx, definition)
					},
				})
			}
		}
	}
	return options.execute(ctx, store, tasks, func(outcome executor.Outcome) (bool, error) {
		if outcome.Err != nil {
			logger.Error("benchmark attempt failed",
				"run_id", metadata.RunID,
				"agent", outcome.Agent,
				"scenario", outcome.ScenarioID,
				"attempt", outcome.Attempt,
				"error", outcome.Err,
			)
			return false, store.WriteAttemptFailure(outcome.Attempt, outcome.ScenarioID, outcome.Agent, outcome.Result, outcome.Err)
		}
		logger.Info("benchmark attempt completed",
			"run_id", metadata.RunID,
			"agent", outcome.Agent,
			"scenario", outcome.ScenarioID,
			"attempt", outcome.Attempt,
			"score", outcome.Result.Grading.Score,
			"full_success", outcome.Result.Grading.FullSuccess,
		)
		return outcome.Result.Grading.FullSuccess, store.WriteAttempt(outcome.Attempt, outcome.Agent, outcome.Result)
	})
}

func validateResumeMetadata(metadata results.RunMetadata, agents []commandagent.Name, repeat int, scenarios []string, retrieval *results.RetrievalProvenance, sampling *results.SamplingProvenance, loop *results.LoopProvenance) error {
	if metadata.RunType != results.RunTypeBenchmark {
		return fmt.Errorf("run %q is not a benchmark run", metadata.RunID)
	}
	wantAgents := agentNamesToStrings(agents)
	if !slices.Equal(metadata.Agents, wantAgents) {
		return fmt.Errorf("resume agents %v do not match run agents %v", wantAgents, metadata.Agents)
	}
	if metadata.RepeatCount != repeat {
		return fmt.Errorf("resume repeat %d does not match run repeat %d", repeat, metadata.RepeatCount)
	}
	if !slices.Equal(metadata.Scenarios, scenarios) {
		return fmt.Errorf("resume scenarios %v do not match run scenarios %v", scenarios, metadata.Scenarios)
	}
	if !equalPointers(metadata.Retrieval, retrieval) {
		return fmt.Errorf("resume retrieval %+v does not match run retrieval %+v", retrieval, metadata.Retrieval)
	}
	if !equalPointers(metadata.Sampling, sampling) {
		return fmt.Errorf("resume sampling %+v does not match run sampling %+v", sampling, metadata.Sampling)
	}
	if !equalPointers(metadata.Loop, loop) {
		return fmt.Errorf("resume loop %+v does not match run loop %+v", loop, metadata.Loop)
	}
	return nil
}

// readSampling records the server's sampler settings for the model and fails
// early when the server is down. OpenAI-compatible APIs record none.
func readSampling(ctx context.Context) (*results.SamplingProvenance, error) {
	client, err := inferenceenv.NewChatClient()
	if err != nil {
		return nil, err
	}
	reader, ok := client.(inference.SamplingReader)
	if !ok {
		return nil, nil
	}
	sampling, err := reader.Sampling(ctx)
	if err != nil {
		return nil, fmt.Errorf("read sampling settings: %w; start the server with make llama-start", err)
	}
	return &results.SamplingProvenance{Model: client.Metadata().Model, Sampling: sampling}, nil
}

func equalPointers[T comparable](a, b *T) bool {
	if a == nil || b == nil {
		return a == b
	}
	return *a == *b
}

type runnerDeps struct {
	executor            command.Executor
	sandboxImageBuilder sandboxintegration.ImageBuilder
	setupImageBuilder   sandboxintegration.ImageBuilder
	sandboxFactory      sandboxintegration.Factory
	newSandbox          func(name, kubeconfigPath string, mounts []docker.Mount) (sandboxintegration.Sandbox, error)
	// harnessSandboxFactory replaces sandboxFactory for the Harness when its
	// kubectl guard is switched on.
	harnessSandboxFactory sandboxintegration.Factory
	setupFactory          sandboxintegration.Factory
	cleanupTimeout        time.Duration
	prefix                *common.Prefix
}

func newRunnerDeps(containers benchmarkconfig.ContainersConfig) (runnerDeps, error) {
	var cleanupTimeout time.Duration
	if seconds := containers.CleanupTimeoutSeconds; seconds != nil {
		if *seconds <= 0 {
			return runnerDeps{}, errors.New("containers.cleanup_timeout_seconds must be greater than 0")
		}
		cleanupTimeout = time.Duration(*seconds * float64(time.Second))
	}
	executor := command.LocalExecutor{Environment: os.Environ()}
	sandboxImageBuilder, err := docker.NewImageBuilder(executor, docker.ImageConfig{
		Image:          containers.Sandbox.Image,
		DockerfilePath: containers.Sandbox.DockerfilePath,
		BuildContext:   containers.Sandbox.BuildContext,
	})
	if err != nil {
		return runnerDeps{}, err
	}
	setupImageBuilder, err := docker.NewImageBuilder(executor, docker.ImageConfig{
		Image:          containers.Setup.Image,
		DockerfilePath: containers.Setup.DockerfilePath,
		BuildContext:   containers.Setup.BuildContext,
	})
	if err != nil {
		return runnerDeps{}, err
	}
	newSandbox := func(name, kubeconfigPath string, mounts []docker.Mount) (sandboxintegration.Sandbox, error) {
		return docker.New(executor, docker.Config{
			Name:           name + sandboxNameSuffix,
			Image:          containers.Sandbox.Image,
			KubeconfigPath: kubeconfigPath,
			Network:        name + sandboxNameSuffix + networkSuffix,
			NetworkTarget:  name + controlPlaneSuffix,
			Layout:         docker.DefaultImageLayout(),
			Mounts:         mounts,
			Security: docker.SecurityConfig{
				ReadOnlyRoot:     true,
				DropCapabilities: true,
				NoNewPrivileges:  true,
			},
		})
	}
	repoRoot, err := os.Getwd()
	if err != nil {
		return runnerDeps{}, fmt.Errorf("resolve repository root: %w", err)
	}
	return runnerDeps{
		cleanupTimeout:      cleanupTimeout,
		executor:            executor,
		sandboxImageBuilder: sandboxImageBuilder,
		setupImageBuilder:   setupImageBuilder,
		newSandbox:          newSandbox,
		sandboxFactory: func(name, kubeconfigPath string) (sandboxintegration.Sandbox, error) {
			return newSandbox(name, kubeconfigPath, nil)
		},
		setupFactory: func(name, kubeconfigPath string) (sandboxintegration.Sandbox, error) {
			kubeconfigDir := filepath.Dir(kubeconfigPath)
			return docker.New(executor, docker.Config{
				Name:    name + setupNameSuffix,
				Image:   containers.Setup.Image,
				Network: containers.Setup.Network,
				Layout:  docker.ImageLayout{User: "root", Workdir: "/workspace"},
				Env:     map[string]string{"KUBECONFIG": kubeconfigPath},
				Mounts: []docker.Mount{
					{Source: repoRoot, Target: repoRoot, ReadOnly: true},
					{Source: kubeconfigDir, Target: kubeconfigDir},
				},
			})
		},
	}, nil
}

// harnessSandboxFactory mounts the kubectl-guard program into the Harness's
// sandbox when the patch syntax check or the server-side dry-run is on, or
// returns nil when neither is.
func harnessSandboxFactory(deps runnerDeps, harness benchmarkconfig.HarnessAgentConfig) (sandboxintegration.Factory, error) {
	if !harness.Mechanisms.PatchSyntaxCheck && !harness.Mechanisms.ServerDryRun {
		return nil, nil
	}
	guard, err := filepath.Abs(strings.TrimSpace(harness.KubectlGuard))
	if err != nil || strings.TrimSpace(harness.KubectlGuard) == "" {
		return nil, errors.New("agents.harness.kubectl_guard is required when patch_syntax_check or server_dry_run is on")
	}
	if info, err := os.Stat(guard); err != nil || info.IsDir() {
		return nil, fmt.Errorf("harness kubectl guard %q not found; build it with `make benchmark-guard`", guard)
	}
	mounts := []docker.Mount{{Source: guard, Target: harnessagent.GuardPath, ReadOnly: true}}
	return func(name, kubeconfigPath string) (sandboxintegration.Sandbox, error) {
		return deps.newSandbox(name, kubeconfigPath, mounts)
	}, nil
}

func newOrchestrationRunner(deps runnerDeps, definition scenario.Definition, agentName commandagent.Name, agentFactory rootagent.Factory, agentSlots chan struct{}) orchestration.Runner {
	return orchestration.Runner{
		Executor:            deps.executor,
		SandboxImageBuilder: deps.sandboxImageBuilder,
		SetupImageBuilder:   deps.setupImageBuilder,
		SandboxFactory:      deps.sandboxFactory,
		SetupFactory:        deps.setupFactory,
		AgentFactory:        agentFactory,
		AgentSlots:          agentSlots,
		Condition:           string(agentName),
		Prefix:              deps.prefix,
		CleanupTimeout:      deps.cleanupTimeout,
		ClusterFactory: func(name string) (clusterintegration.Cluster, error) {
			return kind.New(deps.executor, kind.Config{
				Name:       name,
				ConfigPath: definition.Cluster.Kind.ConfigPath(),
			})
		},
	}
}

func scenarioIDs(definitions []scenario.Definition) []string {
	ids := make([]string, len(definitions))
	for index, definition := range definitions {
		ids[index] = definition.ID
	}
	return ids
}

func agentNamesToStrings(names []commandagent.Name) []string {
	values := make([]string, len(names))
	for index, name := range names {
		values[index] = string(name)
	}
	return values
}
