package harness

import (
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/rag"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/command"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/retrieval"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"
)

type testClient struct {
	messages []inference.Message
	tools    []inference.Tool
}

func (c *testClient) Chat(_ context.Context, messages []inference.Message, tools []inference.Tool, _ inference.Options) (inference.Result, error) {
	c.messages = append([]inference.Message(nil), messages...)
	c.tools = append([]inference.Tool(nil), tools...)
	return inference.Result{Message: inference.Message{Role: "assistant", Content: "Done."}, FinishReason: "stop"}, nil
}

type testShell struct{}

func (testShell) Exec(context.Context, command.Spec) (command.Result, error) {
	return command.Result{}, nil
}

type constantEmbedder struct{}

func (constantEmbedder) Embed(_ context.Context, texts []string) ([][]float32, error) {
	embeddings := make([][]float32, len(texts))
	for index := range texts {
		embeddings[index] = []float32{1, 0}
	}
	return embeddings, nil
}

func testSearch(t *testing.T) *rag.Search {
	t.Helper()
	ctx := context.Background()
	path := retrieval.IndexPath(t.TempDir(), retrieval.Windows)
	documents := []retrieval.Document{{Path: "docs/pods.md", BlobSHA: "a", Title: "Pods", Text: "A Pod runs containers."}}
	_, err := retrieval.BuildIndex(ctx, path, documents, retrieval.Windows, constantEmbedder{}, retrieval.IndexMetadata{CorpusRevision: "pinned", MaxChunkBytes: 1536, WindowOverlap: 256})
	require.NoError(t, err)
	index, err := retrieval.OpenIndex(ctx, path)
	require.NoError(t, err)
	t.Cleanup(func() { _ = index.Close() })
	return &rag.Search{Index: index, Embedder: constantEmbedder{}, Mode: retrieval.Semantic, TopK: 1, MaxBytes: 8192}
}

func readPrompt(t *testing.T, condition string) string {
	t.Helper()
	data, err := os.ReadFile(filepath.Join("..", condition, "prompt.md"))
	require.NoError(t, err)
	return string(data)
}

// The Harness prompt is the frozen skill prompt with the RAG search paragraph
// and one order sentence inserted, nothing else (D-068).
func TestPromptIsFrozenSkillPromptWithSearchParagraph(t *testing.T) {
	skillPrompt := readPrompt(t, "skill")
	var search string
	for paragraph := range strings.SplitSeq(readPrompt(t, "rag"), "\n\n") {
		if strings.HasPrefix(paragraph, "Use `search_docs`") {
			search = strings.TrimSpace(paragraph)
		}
	}
	require.NotEmpty(t, search)
	order := "Load the subsystem skill and its reference before you search, and search again whenever they do not cover the observed field or error."

	insertion := "\n\n" + search + "\n\n" + order
	at := strings.Index(defaultSystemPrompt, insertion)
	require.Positive(t, at, "search paragraph and order sentence are inserted")
	assert.Equal(t, skillPrompt, defaultSystemPrompt[:at]+defaultSystemPrompt[at+len(insertion):])
	assert.True(t, strings.HasPrefix(defaultSystemPrompt[at+len(insertion):], "\n\nLoad `kubectl` as well"))
}

func TestRunOffersSkillAndSearchTools(t *testing.T) {
	client := &testClient{}
	agent, err := New(client, testShell{}, common.Config{MaxTurns: 1, MaxToolCalls: 1, FileTools: true}, "", nil, testSearch(t), Mechanisms{})
	require.NoError(t, err)

	result, err := agent.Run(context.Background(), "Restore the application.")
	require.NoError(t, err)
	assert.Equal(t, "harness", result.Condition)

	var names []string
	for _, tool := range client.tools {
		names = append(names, tool.Name)
	}
	assert.Equal(t, []string{"bash", "read_file", "write_file", "edit_file", "load_skill", "load_reference", "search_docs"}, names)

	require.Len(t, client.messages, 2)
	assert.True(t, strings.HasPrefix(client.messages[0].Content, defaultSystemPrompt+"\n\nAvailable skills:\n"))
	assert.Contains(t, client.messages[0].Content, "- troubleshooting: ")
	assert.Equal(t, "Restore the application.", client.messages[1].Content)
}

func TestAllMechanismsAddTheTwoToolsAndNoPromptText(t *testing.T) {
	client := &testClient{}
	all := Mechanisms{CheckBeforeFinishing: true, PatchSyntaxCheck: true, ServerDryRun: true, RolloutWait: true, Inspect: true, LoopNotice: true}
	agent, err := New(client, testShell{}, common.Config{MaxTurns: 1, MaxToolCalls: 1, FileTools: true}, "", nil, testSearch(t), all)
	require.NoError(t, err)

	_, err = agent.Run(context.Background(), "Restore the application.")
	require.NoError(t, err)
	var names []string
	for _, tool := range client.tools {
		names = append(names, tool.Name)
	}
	assert.Equal(t, []string{"bash", "read_file", "write_file", "edit_file", "load_skill", "load_reference", "search_docs", "rollout_wait", "inspect"}, names)
	assert.True(t, strings.HasPrefix(client.messages[0].Content, defaultSystemPrompt+"\n\nAvailable skills:\n"), "the mechanisms add no prompt text")
}

func TestDisableSkillsOmitsSkillToolsAndPromptRouting(t *testing.T) {
	client := &testClient{}
	customPrompt := "Troubleshoot the cluster with search_docs."
	agent, err := New(client, testShell{}, common.Config{MaxTurns: 1, MaxToolCalls: 1, FileTools: true}, customPrompt, nil, testSearch(t), Mechanisms{
		CheckBeforeFinishing: true,
		DisableSkills:        true,
	})
	require.NoError(t, err)

	_, err = agent.Run(context.Background(), "Restore the application.")
	require.NoError(t, err)

	var names []string
	for _, tool := range client.tools {
		names = append(names, tool.Name)
	}
	assert.Equal(t, []string{"bash", "read_file", "write_file", "edit_file", "search_docs"}, names)
	require.Len(t, client.messages, 2)
	assert.Equal(t, customPrompt, client.messages[0].Content)
}

func TestNewRequiresSearch(t *testing.T) {
	_, err := New(&testClient{}, testShell{}, common.Config{MaxTurns: 1, MaxToolCalls: 1}, "", nil, nil, Mechanisms{})
	assert.ErrorContains(t, err, "search index is required")
}
