package main

import (
	"bytes"
	"encoding/json"
	"flag"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"

	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/retrieval"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/retrieval/evaluation"
)

// topicEmbeddingServer embeds each text by the topic words it contains, as
// llama.cpp's /v1/embeddings would answer.
func topicEmbeddingServer(t *testing.T) {
	t.Helper()
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var request struct {
			Input []string `json:"input"`
		}
		require.NoError(t, json.NewDecoder(r.Body).Decode(&request))
		type embedding struct {
			Index     int       `json:"index"`
			Embedding []float32 `json:"embedding"`
		}
		data := make([]embedding, len(request.Input))
		for index, text := range request.Input {
			vector := []float32{0.01, 0.01, 0.01}
			for topic, word := range []string{"volume", "network", "schedul"} {
				if strings.Contains(strings.ToLower(text), word) {
					vector[topic] = 1
				}
			}
			data[index] = embedding{Index: index, Embedding: vector}
		}
		require.NoError(t, json.NewEncoder(w).Encode(map[string]any{"data": data}))
	}))
	t.Cleanup(server.Close)
	t.Setenv("EMBEDDING_MODEL_NAME", "embeddinggemma")
	t.Setenv("EMBEDDING_PORT", "")
	t.Setenv("EMBEDDING_BASE_URL", server.URL)
}

// corpus commits three documentation pages at a pinned revision, as
// make corpus-download leaves them.
func corpus(t *testing.T) {
	t.Helper()
	dir := t.TempDir()
	checkout := filepath.Join(dir, "website")
	pages := map[string]string{
		"storage.md":   "---\ntitle: Storage\n---\nA PersistentVolumeClaim binds a volume.\n",
		"network.md":   "---\ntitle: Networking\n---\nNetworkPolicy isolates network traffic between Pods.\n",
		"scheduler.md": "---\ntitle: Scheduling\n---\nThe scheduler avoids nodes with taints.\n",
	}
	for name, text := range pages {
		path := filepath.Join(checkout, "content/en/docs", name)
		require.NoError(t, os.MkdirAll(filepath.Dir(path), 0o750))
		require.NoError(t, os.WriteFile(path, []byte(text), 0o600))
	}
	git := func(args ...string) string {
		output, err := exec.CommandContext(t.Context(), "git", append([]string{"-C", checkout, "-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"}, args...)...).Output()
		require.NoError(t, err)
		return strings.TrimSpace(string(output))
	}
	git("init", "--quiet")
	git("add", ".")
	git("commit", "--quiet", "--message", "corpus")
	t.Setenv("CORPUS_DIR", dir)
	t.Setenv("CORPUS_SUBTREE", "content/en/docs")
	t.Setenv("CORPUS_REVISION", git("rev-parse", "HEAD"))
}

func retrievalConfig(t *testing.T, dir string) string {
	t.Helper()
	path := filepath.Join(dir, "config.yaml")
	require.NoError(t, os.WriteFile(path, []byte("retrieval:\n  mode: hybrid\n  chunking: sections\n  top_k: 3\n  max_bytes: 8192\n  index_dir: indexes\n  max_chunk_bytes: 1536\n  window_overlap: 256\n  hybrid_candidates: 50\n  rrf_k: 60\n"), 0o600))
	return path
}

func TestBuildSearchAndEvaluateTheIndexesOfACorpus(t *testing.T) {
	dir := t.TempDir()
	t.Chdir(dir)
	topicEmbeddingServer(t)
	corpus(t)
	config := retrievalConfig(t, dir)

	require.NoError(t, run(t.Context(), []string{"build-index", "--config", config}, &bytes.Buffer{}, &bytes.Buffer{}))
	for _, chunking := range retrieval.Chunkings {
		assert.FileExists(t, retrieval.IndexPath(filepath.Join(dir, "indexes"), chunking))
	}

	var found bytes.Buffer
	require.NoError(t, run(t.Context(), []string{"search", "--config", config, "--mode", "semantic", "--k", "1", "which", "scheduler", "avoids", "taints"}, &found, &bytes.Buffer{}))
	assert.Contains(t, found.String(), "semantic/sections/k=1\n")
	assert.Contains(t, found.String(), "content/en/docs/scheduler.md")
	assert.Contains(t, found.String(), "--- model-visible result")

	queries := filepath.Join(dir, "queries.json")
	require.NoError(t, evaluation.WriteQuerySet(queries, evaluation.QuerySet{Probes: []evaluation.ProbeQueries{{
		Probe:   evaluation.Probe{ID: "K01", Prompt: "Pods avoid tainted nodes", Primary: []string{"content/en/docs/scheduler.md"}, Relevant: []string{"content/en/docs/scheduler.md"}},
		Queries: []string{"scheduler taints", "PersistentVolumeClaim"},
	}}}))
	var report bytes.Buffer
	require.NoError(t, run(t.Context(), []string{"evaluate", "--config", config, "--queries", queries}, &report, &bytes.Buffer{}))
	assert.Contains(t, report.String(), "lexical/sections/k=3")
	assert.Contains(t, report.String(), "selected: ")
	assert.Contains(t, report.String(), "results: results/retrieval/")
	runs, err := os.ReadDir(filepath.Join(dir, "results/retrieval"))
	require.NoError(t, err)
	assert.Len(t, runs, 1)
}

func TestBuildIndexOfOneChunkingAndItsErrors(t *testing.T) {
	dir := t.TempDir()
	topicEmbeddingServer(t)
	corpus(t)
	config := retrievalConfig(t, dir)

	require.NoError(t, run(t.Context(), []string{"build-index", "--config", config, "--chunking", "windows"}, &bytes.Buffer{}, &bytes.Buffer{}))
	assert.FileExists(t, retrieval.IndexPath(filepath.Join(dir, "indexes"), retrieval.Windows))
	assert.NoFileExists(t, retrieval.IndexPath(filepath.Join(dir, "indexes"), retrieval.Sections))

	assert.ErrorContains(t, run(t.Context(), []string{"build-index", "--config", config, "--chunking", "pages"}, &bytes.Buffer{}, &bytes.Buffer{}), "pages")
	t.Setenv("CORPUS_REVISION", "")
	assert.ErrorContains(t, run(t.Context(), []string{"build-index", "--config", config}, &bytes.Buffer{}, &bytes.Buffer{}), "CORPUS_REVISION are required")
	t.Setenv("EMBEDDING_MODEL_NAME", "")
	assert.ErrorContains(t, run(t.Context(), []string{"search", "--config", config, "taints"}, &bytes.Buffer{}, &bytes.Buffer{}), "EMBEDDING_MODEL_NAME")
}

func TestSearchRejectsInvalidOverrides(t *testing.T) {
	config := retrievalConfig(t, t.TempDir())
	for args, message := range map[string]string{
		"--mode dense":       "dense",
		"--chunking pages":   "pages",
		"--k -1":             "--k must be positive",
		"--config /missing/": "missing",
	} {
		arguments := append([]string{"search", "--config", config}, strings.Fields(args)...)
		assert.ErrorContains(t, run(t.Context(), append(arguments, "taints"), &bytes.Buffer{}, &bytes.Buffer{}), message, args)
	}
}

func TestEvaluateNeedsAQuerySetAndItsIndexes(t *testing.T) {
	dir := t.TempDir()
	topicEmbeddingServer(t)
	config := retrievalConfig(t, dir)

	assert.ErrorContains(t, run(t.Context(), []string{"evaluate", "--config", config}, &bytes.Buffer{}, &bytes.Buffer{}), "--queries is required")
	assert.Error(t, run(t.Context(), []string{"evaluate", "--config", config, "--queries", filepath.Join(dir, "missing.json")}, &bytes.Buffer{}, &bytes.Buffer{}))
	queries := filepath.Join(dir, "queries.json")
	require.NoError(t, evaluation.WriteQuerySet(queries, evaluation.QuerySet{}))
	assert.Error(t, run(t.Context(), []string{"evaluate", "--config", config, "--queries", queries}, &bytes.Buffer{}, &bytes.Buffer{}))
}

func TestHelpPrintsTheUsage(t *testing.T) {
	var log bytes.Buffer
	assert.ErrorIs(t, run(t.Context(), []string{"--help"}, &bytes.Buffer{}, &log), errHelp())
	assert.Contains(t, log.String(), "retrieval build-index")

	log.Reset()
	assert.ErrorIs(t, run(t.Context(), []string{"search", "-h"}, &bytes.Buffer{}, &log), errHelp())
	assert.Contains(t, log.String(), "Options:")
}

func TestConfigPathsAreKeptInOverlayOrder(t *testing.T) {
	var paths stringList
	require.NoError(t, paths.Set("base.yaml"))
	require.NoError(t, paths.Set("overlay.yaml"))

	assert.Equal(t, "base.yaml,overlay.yaml", paths.String())
}

func errHelp() error { return flag.ErrHelp }

func TestGenerateQueriesFreezesTheModelsQueriesForEachProbe(t *testing.T) {
	dir := t.TempDir()
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/v1/chat/completions":
			_, _ = w.Write([]byte(`{"choices":[{"message":{"role":"assistant","content":"1. taints and tolerations\n2. node affinity\n3. scheduler predicates"}}]}`))
		default:
			http.NotFound(w, r)
		}
	}))
	defer server.Close()
	t.Setenv("INFERENCE_PROVIDER", "llama")
	t.Setenv("LLAMA_MODEL_NAME", "qwen")
	t.Setenv("LLAMA_BASE_URL", server.URL)
	probes := filepath.Join(dir, "context-tasks.json")
	require.NoError(t, os.WriteFile(probes, []byte(`{"tasks":[{"id":"K01","prompt":"Why do Pods avoid a node?","source":"content/en/docs/scheduler.md"}]}`), 0o600))
	out := filepath.Join(dir, "queries.json")

	require.NoError(t, run(t.Context(), []string{"generate-queries", "--probes", probes, "--out", out}, &bytes.Buffer{}, &bytes.Buffer{}))

	set, _, err := evaluation.LoadQuerySet(out)
	require.NoError(t, err)
	require.Len(t, set.Probes, 1)
	assert.Equal(t, []string{"taints and tolerations", "node affinity", "scheduler predicates"}, set.Probes[0].Queries)
	assert.Equal(t, "qwen", set.Model.Model)
	assert.Equal(t, 42, set.Seed)
	assert.ErrorContains(t, run(t.Context(), []string{"generate-queries", "--probes", probes, "--out", out}, &bytes.Buffer{}, &bytes.Buffer{}), "frozen")
	assert.Error(t, run(t.Context(), []string{"generate-queries", "--probes", filepath.Join(dir, "missing.json"), "--out", out}, &bytes.Buffer{}, &bytes.Buffer{}))
}
