package agent

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	benchmarkconfig "github.com/Nasus20202/MastersThesis/benchmark/cmd/internal/config"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/retrieval"
)

// embeddingServer answers every text with the same vector, as llama.cpp's
// /v1/embeddings would; healthy false makes it fail.
func embeddingServer(t *testing.T, healthy bool) {
	t.Helper()
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if !healthy {
			http.Error(w, "loading model", http.StatusServiceUnavailable)
			return
		}
		var request struct {
			Input []string `json:"input"`
		}
		require.NoError(t, json.NewDecoder(r.Body).Decode(&request))
		data := make([]map[string]any, len(request.Input))
		for index := range request.Input {
			data[index] = map[string]any{"index": index, "embedding": []float32{1, 0}}
		}
		require.NoError(t, json.NewEncoder(w).Encode(map[string]any{"data": data}))
	}))
	t.Cleanup(server.Close)
	t.Setenv("EMBEDDING_MODEL_NAME", "embeddinggemma")
	t.Setenv("EMBEDDING_PORT", "")
	t.Setenv("EMBEDDING_BASE_URL", server.URL)
	// make exports the pinned embedding model; this index records none.
	for _, name := range []string{"EMBEDDING_MODEL_REPOSITORY", "EMBEDDING_MODEL_REVISION", "EMBEDDING_MODEL_FILE", "EMBEDDING_MODEL_SHA256"} {
		t.Setenv(name, "")
	}
}

func retrievalSettings(dir string) benchmarkconfig.RetrievalConfig {
	value := func(v int) *int { return &v }
	return benchmarkconfig.RetrievalConfig{
		Mode: "hybrid", Chunking: "sections", TopK: value(3), MaxBytes: value(8192), IndexDir: dir,
		MaxChunkBytes: value(1536), WindowOverlap: value(256), HybridCandidates: value(50), RRFK: value(60),
	}
}

func TestOpenSearchRecordsTheIndexAndEmbeddingProvenance(t *testing.T) {
	embeddingServer(t, true)
	t.Setenv("CORPUS_REVISION", "rev-1")
	dir := t.TempDir()
	settings := retrievalSettings(dir)
	open := func() error {
		search, provenance, err := OpenSearch(t.Context(), settings)
		if err != nil {
			return err
		}
		defer search.Index.Close()
		assert.Equal(t, "hybrid", provenance.Mode)
		assert.Equal(t, "rev-1", provenance.CorpusRevision)
		assert.Len(t, provenance.IndexSHA256, 64)
		assert.Equal(t, 3, search.TopK)
		return nil
	}

	assert.ErrorContains(t, open(), "hash retrieval index")

	embedder := fixedEmbedder{}
	_, err := retrieval.BuildIndex(t.Context(), retrieval.IndexPath(dir, retrieval.Sections), []retrieval.Document{
		{Path: "docs/a.md", Title: "A", Text: "Pods run containers."},
	}, retrieval.Sections, embedder, retrieval.IndexMetadata{CorpusRevision: "rev-1", MaxChunkBytes: 1536})
	require.NoError(t, err)
	require.NoError(t, open())

	settings.Empty = true
	emptySearch, emptyProvenance, err := OpenSearch(t.Context(), settings)
	require.NoError(t, err)
	defer emptySearch.Index.Close()
	assert.True(t, emptySearch.Empty)
	assert.True(t, emptyProvenance.Empty)
}

func TestOpenSearchFailsBeforeAnyAttemptWhenEmbeddingIsDown(t *testing.T) {
	embeddingServer(t, false)

	_, _, err := OpenSearch(t.Context(), retrievalSettings(t.TempDir()))
	assert.ErrorContains(t, err, "start it with make embedding-start")

	settings := retrievalSettings(t.TempDir())
	settings.Mode = "dense"
	_, _, err = OpenSearch(t.Context(), settings)
	assert.ErrorContains(t, err, "dense")
}

type fixedEmbedder struct{}

func (fixedEmbedder) Embed(_ context.Context, texts []string) ([][]float32, error) {
	embeddings := make([][]float32, len(texts))
	for index := range texts {
		embeddings[index] = []float32{1, 0}
	}
	return embeddings, nil
}
