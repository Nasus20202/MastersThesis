package ui

import (
	"strings"
	"testing"

	"github.com/stretchr/testify/assert"
)

func TestCountAddsThousandsSeparators(t *testing.T) {
	assert.Equal(t, "0", Count(0))
	assert.Equal(t, "999", Count(999))
	assert.Equal(t, "1,000", Count(1000))
	assert.Equal(t, "1,234,567", Count(1234567))
	assert.Equal(t, "-1,234", Count(-1234))
}

func TestTruncateKeepsTheWidthWithAnEllipsis(t *testing.T) {
	assert.Equal(t, "", Truncate("anything", 0))
	assert.Equal(t, "short", Truncate("short", 10))
	assert.Equal(t, "kube…", Truncate("kubernetes", 5))
	assert.Equal(t, "日…", Truncate("日本語", 4)) // wide characters count twice

	assert.Equal(t, "short", TruncatePlain("short", 10))
	assert.Equal(t, "kube…", TruncatePlain("kubernetes", 5))
	assert.Equal(t, "k", TruncatePlain("kubernetes", 1))
	assert.Equal(t, "", TruncatePlain("kubernetes", 0))
}

func TestLinesAreCountedFittedAndWrapped(t *testing.T) {
	assert.Equal(t, 0, LineCount(""))
	assert.Equal(t, 2, LineCount("a\nb"))
	assert.Equal(t, "a\nb", FitHeight("a\nb\nc", 2))
	assert.Equal(t, "a\n\n", FitHeight("a", 3))
	assert.Equal(t, "", Window(nil, 0, 3))

	wrapped := WrapPreview(strings.Repeat("word ", 40), 20, 3)
	assert.Len(t, wrapped, 4)
	assert.Regexp(t, `^… \d+ more lines$`, wrapped[3])
	assert.Equal(t, []string{"short"}, WrapPreview("  short  ", 20, 3))
}

func TestSmallFormatters(t *testing.T) {
	assert.Equal(t, "first", FirstLine("first\nsecond"))
	assert.Equal(t, "only", FirstLine("only"))
	assert.Equal(t, "abcdef12", ShortRevision("abcdef1234567890"))
	assert.Equal(t, "abc", ShortRevision("abc"))
	assert.Equal(t, "–", ShortRevision(""))
	assert.Equal(t, "yes", YesNo(true))
	assert.Equal(t, "no", YesNo(false))
}
