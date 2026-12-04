// Package harness implements the Harness condition: the skill condition's
// prompt, skills and tools together with the RAG condition's search_docs
// tool (D-048, D-068).
package harness

import (
	_ "embed"
	"errors"
	"io/fs"
	"strings"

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

// New builds the Harness condition. A blank systemPrompt uses the embedded
// prompt.md and nil files use the skill condition's embedded skills. The
// available skills are appended to the system prompt, as in the skill
// condition.
func New(client inference.Client, shell common.Shell, config common.Config, systemPrompt string, files fs.FS, search *rag.Search) (*common.Condition, error) {
	if strings.TrimSpace(systemPrompt) == "" {
		systemPrompt = defaultSystemPrompt
	}
	if search == nil || search.Index == nil {
		return nil, errors.New("harness search index is required")
	}
	prompt, err := skill.RoutingPrompt(systemPrompt, files)
	if err != nil {
		return nil, err
	}
	tools, err := common.NewSandboxTools(shell, config)
	if err != nil {
		return nil, err
	}
	tools = append(tools, skill.Tools(files)...)
	tools = append(tools, rag.SearchTool(search))
	return common.NewCondition("harness", client, tools, config, prompt, nil)
}
