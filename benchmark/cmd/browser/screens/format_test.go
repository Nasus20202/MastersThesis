package screens

import (
	"testing"

	"github.com/stretchr/testify/assert"
)

func TestShortModel(t *testing.T) {
	assert.Equal(t, "gemma-4-E4B", shortModel("gemma-4-E4B-it-qat-UD-Q4_K_XL"))
	assert.Equal(t, "Qwen3.5-9B", shortModel("Qwen3.5-9B-Q4_K_M"))
	assert.Equal(t, "plain", shortModel("plain"))
}

func TestModelLabel(t *testing.T) {
	assert.Equal(t, "Qwen3.5-4B", modelLabel("Qwen3.5-4B-Q4_K_M"))
	assert.Equal(t, "Qwen3.5-4B + qwen35-9b", modelLabel("Qwen3.5-4B-Q4_K_M-lora-qwen35-9b-data"))
	assert.Equal(t, "Qwen3.5-9B + deepseek-flash", modelLabel("Qwen3.5-9B-Q4_K_M-lora-deepseek-flash-data"))
	assert.Equal(t, "base", adapterName("Qwen3.5-9B-Q4_K_M"))
	assert.Equal(t, "deepseek-flash", adapterName("Qwen3.5-9B-Q4_K_M-lora-deepseek-flash-data"))
	assert.Equal(t, "gemma-4-E2B + qwen35-9b-truncated",
		modelLabel("gemma-4-E2B-it-qat-UD-Q4_K_XL-lora-qwen35-9b-truncated"))
}
