package components

import (
	"strings"
	"testing"

	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	"github.com/Nasus20202/MastersThesis/benchmark/cmd/browser/ui"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
)

func TestBuildFlattensMessagesIntoSelectableCards(t *testing.T) {
	messages := []inference.Message{
		{Role: "user", Content: "Restore the deployment."},
		{Role: "assistant", Content: "Checking the workload."},
	}
	layout := Build(messages, nil, 1, nil, ui.NewRenderer(60), 60)
	require.NotEmpty(t, layout.Lines)
	require.Len(t, layout.MessageSpans, 2)
	require.NotEmpty(t, layout.CardSpans)
	assert.Contains(t, layout.Lines[0], "user")
}

func TestBuildCollapsesLongMessagesUntilExpanded(t *testing.T) {
	long := ""
	for range 40 {
		long += "detail line\n"
	}
	messages := []inference.Message{{Role: "assistant", Content: long}}

	collapsed := Build(messages, nil, -1, nil, ui.NewRenderer(60), 60)
	expanded := Build(messages, nil, -1, map[int]bool{0: true}, ui.NewRenderer(60), 60)
	assert.Less(t, len(collapsed.Lines), len(expanded.Lines))
	assert.Contains(t, strings.Join(collapsed.Lines, "\n"), "expand")
}

func TestBuildRendersReasoningBeforeContent(t *testing.T) {
	messages := []inference.Message{{Role: "assistant", ReasoningContent: "weigh the options", Content: "final answer"}}
	cards := render(messages, nil, nil, ui.NewRenderer(60))
	require.Len(t, cards, 2)
	assert.Equal(t, "reasoning", cards[0].title)
	assert.Equal(t, "assistant", cards[1].title)

	layout := Build(messages, nil, -1, nil, ui.NewRenderer(60), 60)
	require.Len(t, layout.CardSpans, 2)
	assert.Contains(t, strings.Join(layout.Lines, "\n"), "reasoning")
}

func TestBuildMarksMessagesAHarnessMechanismWroteOrChanged(t *testing.T) {
	notice := "This command has returned the same result 3 times."
	messages := []inference.Message{
		{Role: "user", Content: "Fix it."},
		{Role: "assistant", ToolCalls: []inference.ToolCall{{Name: "bash", Arguments: `{"command":"kubectl get pods"}`}}},
		{Role: "tool", Content: "NAME READY\n" + notice},
		{Role: "assistant", Content: "Done."},
		{Role: "user", Content: "Before you finish, the cluster shows:\n- Pod default/a is Pending"},
		{Role: "assistant", ToolCalls: []inference.ToolCall{{Name: "bash", Arguments: `{"command":"kubectl get pods"}`}}},
		{Role: "tool", Content: "NAME READY\n" + notice},
	}
	firings := []common.Firing{
		{Mechanism: "loop_notice", Turn: 1, Text: notice},
		{Mechanism: "check_before_finishing", Turn: 2, Text: messages[4].Content},
	}

	marks := harnessMarks(messages, firings)

	assert.Equal(t, map[int][]string{2: {"loop_notice"}, 4: {"check_before_finishing"}}, marks, "a firing marks only its own turn")
	layout := Build(messages, firings, -1, nil, ui.NewRenderer(80), 80)
	assert.Contains(t, strings.Join(layout.Lines, "\n"), "harness: check_before_finishing")
}
