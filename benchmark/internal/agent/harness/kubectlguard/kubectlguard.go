// Package kubectlguard is the Harness's kubectl guard (D-048, D-067), run in
// the sandbox in place of kubectl so it sees each invocation's real arguments
// and standard input.
//
// B, patch syntax check: an inline patch body that does not parse is not run.
// C, server-side dry-run: apply, patch, replace, create and set run with
// --dry-run=server first; on failure the real command never runs.
//
// Each firing ends standard error with Marker + mechanism, which the Harness
// counts and removes.
package kubectlguard

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os/exec"
	"slices"
	"strings"
)

const (
	PatchSyntaxCheck = "patch_syntax_check"
	ServerDryRun     = "server_dry_run"
)

const Marker = "##harness-fired:"

var dryRunVerbs = []string{"apply", "patch", "replace", "create", "set"}

// flagsWithValue are global kubectl flags whose value is the next word.
var flagsWithValue = []string{"-n", "--namespace", "--context", "--kubeconfig", "--cluster", "--user", "-s", "--server"}

// Verb returns the first argument that is not a global flag or its value, and
// the arguments after it.
func Verb(args []string) (string, []string) {
	for index := 0; index < len(args); index++ {
		word := args[index]
		if strings.HasPrefix(word, "-") {
			if slices.Contains(flagsWithValue, word) {
				index++
			}
			continue
		}
		return word, args[index+1:]
	}
	return "", nil
}

// Guard decides what happens to one kubectl invocation.
type Guard struct {
	Kubectl    string // path of the real kubectl
	PatchCheck bool   // mechanism B
	DryRun     bool   // mechanism C
}

// Run handles one invocation and returns its exit code. stdin, when not nil,
// serves every run.
func (g Guard) Run(ctx context.Context, args []string, stdin []byte, stdout, stderr io.Writer) int {
	verb, _ := Verb(args)
	local := hasFlag(args, "--local")

	if g.PatchCheck && verb == "patch" && !local {
		if body, ok := flagValue(args, "-p", "--patch"); ok {
			if message := g.patchError(ctx, args, body, stdin); message != "" {
				fmt.Fprintln(stderr, strings.TrimSuffix(message, "\n"))
				return fire(stderr, PatchSyntaxCheck, 1)
			}
		}
	}

	if g.DryRun && slices.Contains(dryRunVerbs, verb) && !local && !hasFlag(args, "--dry-run") {
		var out, errOut bytes.Buffer
		code := g.run(ctx, append(slices.Clone(args), "--dry-run=server"), stdin, &out, &errOut)
		if code != 0 && !strings.Contains(errOut.String(), "unknown flag: --dry-run") {
			stdout.Write(out.Bytes())
			stderr.Write(errOut.Bytes())
			return fire(stderr, ServerDryRun, code)
		}
	}

	return g.run(ctx, args, stdin, stdout, stderr)
}

// Guards reports whether the guard acts on a kubectl verb.
func Guards(verb string) bool { return slices.Contains(dryRunVerbs, verb) }

// ReadsStdin reports -f - and -f /dev/stdin.
func ReadsStdin(args []string) bool {
	value, ok := flagValue(args, "-f", "--filename")
	return ok && (value == "-" || value == "/dev/stdin")
}

// patchError returns the parse error of an inline patch body, or "".
func (g Guard) patchError(ctx context.Context, args []string, body string, stdin []byte) string {
	var document any
	if json.Unmarshal([]byte(body), &document) != nil {
		// Not JSON: kubectl's own parser decides whether it is valid YAML.
		var errOut bytes.Buffer
		code := g.run(ctx, append(slices.Clone(args), "--dry-run=client", "-o", "name"), stdin, io.Discard, &errOut)
		message := errOut.String()
		if code != 0 && (strings.Contains(message, "unable to parse") || strings.Contains(message, "yaml:") || strings.Contains(message, "json:")) {
			return message
		}
		return ""
	}
	if patchType, _ := flagValue(args, "--type"); patchType == "json" && !isJSONPatch(document) {
		return `error: a --type=json patch must be a list of operations, each with "op" and "path"`
	}
	return ""
}

func isJSONPatch(document any) bool {
	operations, ok := document.([]any)
	if !ok {
		return false
	}
	for _, operation := range operations {
		fields, ok := operation.(map[string]any)
		if !ok || fields["op"] == nil || fields["path"] == nil {
			return false
		}
	}
	return true
}

func (g Guard) run(ctx context.Context, args []string, stdin []byte, stdout, stderr io.Writer) int {
	cmd := exec.CommandContext(ctx, g.Kubectl, args...)
	if stdin != nil {
		cmd.Stdin = bytes.NewReader(stdin)
	}
	cmd.Stdout, cmd.Stderr = stdout, stderr
	err := cmd.Run()
	if exitErr := (*exec.ExitError)(nil); errors.As(err, &exitErr) {
		return exitErr.ExitCode()
	}
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	return 0
}

func fire(stderr io.Writer, mechanism string, code int) int {
	fmt.Fprintln(stderr, Marker+mechanism)
	return code
}

// flagValue reads `name value` and `name=value`.
func flagValue(args []string, names ...string) (string, bool) {
	for index, word := range args {
		for _, name := range names {
			if word == name && index+1 < len(args) {
				return args[index+1], true
			}
			if value, ok := strings.CutPrefix(word, name+"="); ok {
				return value, true
			}
		}
	}
	return "", false
}

func hasFlag(args []string, name string) bool {
	return slices.ContainsFunc(args, func(word string) bool { return word == name || strings.HasPrefix(word, name+"=") })
}
