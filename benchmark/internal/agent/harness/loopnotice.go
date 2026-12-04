package harness

import (
	"context"
	"encoding/json"
	"fmt"
	"regexp"
	"slices"
	"strings"
	"sync"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/common"
	"github.com/Nasus20202/MastersThesis/benchmark/internal/integrations/inference"
)

// Mechanism F, the loop notice (D-048, D-067): when the same read-only bash
// command returns the same output a number of times in a row (Repeats in the
// config) with no write in between, one line is appended to the last result,
// once per command. Outputs are compared with ages and timestamps masked, so
// a `kubectl get` whose AGE column is the only change counts as the same
// result.
const (
	loopMechanism    = "loop_notice"
	loopNoticeFormat = "This command has returned the same result %d times. Repeating it will not change the outcome; either act on it or finish."
)

// kubectlWriteVerbs change cluster state. A bash command that runs one is a
// write and resets the notice.
var kubectlWriteVerbs = []string{
	"annotate", "apply", "autoscale", "certificate", "cordon", "create", "delete", "drain",
	"edit", "expose", "label", "patch", "replace", "run", "scale", "set", "taint", "uncordon",
}

// rolloutWriteSubcommands are the kubectl rollout subcommands that change
// state; history and status only read.
var rolloutWriteSubcommands = []string{"pause", "restart", "resume", "undo"}

// fileWriteTools change sandbox files and reset the notice like a write.
var fileWriteTools = []string{"write_file", "edit_file"}

type loopState struct {
	mu       sync.Mutex
	recorder *common.Recorder
	repeats  int
	last     map[string]string // command → last output since the last write
	seen     map[string]int    // command → times in a row it returned last
	notified map[string]bool
}

func newLoopState(recorder *common.Recorder, repeats int) *loopState {
	return &loopState{recorder: recorder, repeats: repeats, last: map[string]string{}, seen: map[string]int{}, notified: map[string]bool{}}
}

// reset forgets all outputs: a write, or a message from the check before
// finishing, starts the count again.
func (s *loopState) reset() {
	s.mu.Lock()
	defer s.mu.Unlock()
	clear(s.last)
	clear(s.seen)
}

// Ages and timestamps change between otherwise equal outputs: kubectl's AGE
// and LAST SEEN columns (45s, 5m10s, 3d4h) and the RFC 3339 times of YAML
// output and logs.
var (
	ages       = regexp.MustCompile(`\b\d+[smhdy](\d+[smhd])?\b`)
	timestamps = regexp.MustCompile(`\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}\S*`)
)

func maskTimes(output string) string {
	return ages.ReplaceAllString(timestamps.ReplaceAllString(output, "<time>"), "<age>")
}

// observe records one bash result and returns the notice when it fires.
func (s *loopState) observe(command, output string) string {
	s.mu.Lock()
	defer s.mu.Unlock()
	output = maskTimes(output)
	if previous, ok := s.last[command]; ok && previous == output {
		s.seen[command]++
	} else {
		s.last[command] = output
		s.seen[command] = 1
	}
	if s.seen[command] < s.repeats || s.notified[command] {
		return ""
	}
	s.notified[command] = true
	return fmt.Sprintf(loopNoticeFormat, s.repeats)
}

// loopTool wraps one tool. Bash results are compared; writes reset.
type loopTool struct {
	common.Tool
	state *loopState
}

func (t loopTool) Execute(ctx context.Context, call inference.ToolCall) common.ToolResult {
	result := t.Tool.Execute(ctx, call)
	name := t.Definition().Name
	if slices.Contains(fileWriteTools, name) {
		t.state.reset()
		return result
	}
	if name != "bash" {
		return result
	}
	var arguments struct {
		Command string `json:"command"`
	}
	if json.Unmarshal([]byte(call.Arguments), &arguments) != nil {
		return result
	}
	command := strings.TrimSpace(arguments.Command)
	switch {
	case isWrite(command):
		t.state.reset()
	case isWait(command):
	default:
		if notice := t.state.observe(command, result.Content); notice != "" {
			t.state.recorder.Fire(ctx, loopMechanism, notice)
			result.Content = strings.TrimRight(result.Content, "\n") + "\n" + notice
		}
	}
	return result
}

// isWait reports commands that wait for something and are expected to repeat.
func isWait(command string) bool {
	for _, invocation := range kubectlInvocations(command) {
		if verb, rest := kubectlVerb(invocation); verb == "wait" || (verb == "rollout" && firstWord(rest) == "status") {
			return true
		}
	}
	return slices.Contains(shellWords(command), "sleep")
}

// isWrite reports a bash command that runs a kubectl verb that changes the
// cluster.
func isWrite(command string) bool {
	for _, invocation := range kubectlInvocations(command) {
		verb, rest := kubectlVerb(invocation)
		if slices.Contains(kubectlWriteVerbs, verb) || (verb == "rollout" && slices.Contains(rolloutWriteSubcommands, firstWord(rest))) {
			return true
		}
	}
	return false
}

// shellSeparators end a word in a bash command: whitespace, the operators
// that chain or pipe commands (; | &), and the characters that open a
// subshell or a command substitution (( ) ` $). Splitting at them finds the
// kubectl in `a && kubectl ...`, `x=$(kubectl ...)` or `(kubectl ...)`.
const shellSeparators = " \t\n;|&()`$"

// shellWords splits a command into words at shellSeparators. It does not
// parse quotes; it only has to find kubectl and the verb after it.
func shellWords(command string) []string {
	return strings.FieldsFunc(command, func(r rune) bool { return strings.ContainsRune(shellSeparators, r) })
}

// kubectlInvocations returns the words after each kubectl in command.
func kubectlInvocations(command string) [][]string {
	words := shellWords(command)
	var invocations [][]string
	for index, word := range words {
		if word == "kubectl" || strings.HasSuffix(word, "/kubectl") {
			invocations = append(invocations, words[index+1:])
		}
	}
	return invocations
}

// flagsWithValue are global kubectl flags whose value is the next word.
var flagsWithValue = []string{"-n", "--namespace", "--context", "--kubeconfig", "--cluster", "--user", "-s", "--server"}

// kubectlVerb returns the first word after kubectl that is not a flag, and
// the words after it.
func kubectlVerb(words []string) (string, []string) {
	for index := 0; index < len(words); index++ {
		word := words[index]
		if strings.HasPrefix(word, "-") {
			if slices.Contains(flagsWithValue, word) {
				index++
			}
			continue
		}
		return word, words[index+1:]
	}
	return "", nil
}

func firstWord(words []string) string {
	verb, _ := kubectlVerb(words)
	return verb
}
