// Package skill implements the skill condition: a tool loop that can
// discover and load Kubernetes troubleshooting skills.
package skill

import (
	"embed"
	"io/fs"
	"strings"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
)

//go:embed prompt.md
var defaultSystemPrompt string

//go:embed skills
var defaultSkillFiles embed.FS

// New builds the skill condition. A blank systemPrompt uses the embedded
// prompt.md and nil files use the embedded skills directory. The available
// skills are appended to the system prompt.
func New(client inference.Client, shell common.Shell, config common.Config, systemPrompt string, files fs.FS) (*common.Condition, error) {
	if strings.TrimSpace(systemPrompt) == "" {
		systemPrompt = defaultSystemPrompt
	}
	prompt, err := RoutingPrompt(systemPrompt, files)
	if err != nil {
		return nil, err
	}
	tools, err := common.NewSandboxTools(shell, config)
	if err != nil {
		return nil, err
	}
	return common.NewCondition("skill", client, append(tools, Tools(files)...), config, prompt, nil)
}

// RoutingPrompt appends the list of available skills to prompt. Nil files use
// the embedded skills directory.
func RoutingPrompt(prompt string, files fs.FS) (string, error) {
	return routingSystemPrompt(prompt, skillFiles(files))
}

// Tools returns the load_skill and load_reference tools over files. Nil files
// use the embedded skills directory.
func Tools(files fs.FS) []common.Tool {
	files = skillFiles(files)
	return []common.Tool{skillTool{files: files}, referenceTool{files: files}}
}

func skillFiles(files fs.FS) fs.FS {
	if files == nil {
		return defaultSkillFiles
	}
	return files
}
