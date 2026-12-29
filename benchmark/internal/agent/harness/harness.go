// Package harness implements the Harness condition: the skill condition's
// prompt, skills and tools together with the RAG condition's search_docs
// tool (D-048, D-068), plus mechanisms that each answer a measured failure
// and can be switched off one by one for the ablation.
package harness

import (
	"context"
	_ "embed"
	"errors"
	"io/fs"
	"strings"
	"time"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/rag"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/skill"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
)

// prompt.md is the frozen skill prompt with the RAG condition's search
// paragraph and one sentence on order inserted after the paragraph on
// subsystem skills and references.
//
//go:embed prompt.md
var defaultSystemPrompt string

// Mechanisms switches each mechanism on. The zero value is the Harness
// without mechanisms, the ablation of #35.
type Mechanisms struct {
	CheckBeforeFinishing bool // A
	PatchSyntaxCheck     bool // B
	ServerDryRun         bool // C
	RolloutWait          bool // D
	Inspect              bool // E
	LoopNotice           bool // F
	DisableSkills        bool // post-hoc skill-free ablation

	Check       CheckLimits // of A
	LoopRepeats int         // of F: equal results in a row before the notice
}

// names lists the switched-on mechanisms.

func (m Mechanisms) names() []string {
	var names []string
	if m.CheckBeforeFinishing {
		names = append(names, checkMechanism)
	}
	if m.PatchSyntaxCheck {
		names = append(names, patchCheckMechanism)
	}
	if m.ServerDryRun {
		names = append(names, dryRunMechanism)
	}
	if m.RolloutWait {
		names = append(names, rolloutMechanism)
	}
	if m.Inspect {
		names = append(names, inspectMechanism)
	}
	if m.LoopNotice {
		names = append(names, loopMechanism)
	}
	return names
}

// New builds the Harness condition. A blank systemPrompt uses the embedded
// prompt.md and nil files use the skill condition's embedded skills. The
// available skills are appended to the system prompt, as in the skill
// condition. Each call builds fresh mechanism state, so one condition serves
// one attempt.
func New(client inference.Client, shell common.Shell, config common.Config, systemPrompt string, files fs.FS, search *rag.Search, mechanisms Mechanisms) (*common.Condition, error) {
	if strings.TrimSpace(systemPrompt) == "" {
		systemPrompt = defaultSystemPrompt
	}
	if search == nil || search.Index == nil {
		return nil, errors.New("harness search index is required")
	}
	prompt := systemPrompt
	if !mechanisms.DisableSkills {
		var err error
		prompt, err = skill.RoutingPrompt(systemPrompt, files)
		if err != nil {
			return nil, err
		}
	}
	recorder := common.NewRecorder(mechanisms.names()...)
	tools, err := common.NewSandboxTools(shell, config)
	if err != nil {
		return nil, err
	}
	if mechanisms.PatchSyntaxCheck || mechanisms.ServerDryRun {
		guarded := &guardedShell{Shell: shell, patchCheck: mechanisms.PatchSyntaxCheck, dryRun: mechanisms.ServerDryRun}
		// Only the bash tool runs through the guard; the file tools do not.
		bash, err := common.NewSandboxTools(guarded, common.Config{MaxOutputBytes: config.MaxOutputBytes})
		if err != nil {
			return nil, err
		}
		tools[0] = guardTool{Tool: bash[0], recorder: recorder} // bash comes first
	}
	if !mechanisms.DisableSkills {
		tools = append(tools, skill.Tools(files)...)
	}
	tools = append(tools, rag.SearchTool(search))
	if mechanisms.RolloutWait {
		tools = append(tools, rolloutTool{shell: shell, recorder: recorder, now: time.Now, sleep: sleepContext})
	}
	if mechanisms.Inspect {
		tools = append(tools, inspectTool{shell: shell, recorder: recorder})
	}

	hooks := common.Hooks{Recorder: recorder}
	var loop *loopState
	if mechanisms.LoopNotice {
		loop = newLoopState(recorder, mechanisms.LoopRepeats)
		for index, tool := range tools {
			tools[index] = loopTool{Tool: tool, state: loop}
		}
	}
	if mechanisms.CheckBeforeFinishing {
		check := &finishCheck{shell: shell, recorder: recorder, limits: mechanisms.Check, now: time.Now}
		// The condition is built before the scenario's setup.
		hooks.Start = func(started time.Time) { check.start = started }
		hooks.BeforeStop = func(ctx context.Context) string {
			text := check.run(ctx)
			if text != "" && loop != nil {
				loop.reset()
			}
			return text
		}
	}
	return common.NewHookedCondition("harness", client, tools, config, prompt, hooks)
}
