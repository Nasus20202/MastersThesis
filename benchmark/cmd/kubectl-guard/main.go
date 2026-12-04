// Command kubectl-guard is mounted in the sandbox as kubectl for the Harness's
// bash commands (see package kubectlguard). Build it without cgo so it runs in
// any sandbox image.
package main

import (
	"context"
	"fmt"
	"io"
	"os"
	"syscall"

	"github.com/Nasus20202/MastersThesis/benchmark/internal/agent/harness/kubectlguard"
)

const defaultKubectl = "/usr/local/bin/kubectl"

func main() {
	guard := kubectlguard.Guard{
		Kubectl:    defaultKubectl,
		PatchCheck: os.Getenv("HARNESS_PATCH_CHECK") == "1",
		DryRun:     os.Getenv("HARNESS_DRY_RUN") == "1",
	}
	if path := os.Getenv("HARNESS_KUBECTL"); path != "" {
		guard.Kubectl = path
	}
	args := os.Args[1:]
	verb, _ := kubectlguard.Verb(args)
	if !guard.PatchCheck && !guard.DryRun || !kubectlguard.Guards(verb) {
		// Become the real kubectl, so logs -f and exec stream as usual.
		err := syscall.Exec(guard.Kubectl, append([]string{"kubectl"}, args...), os.Environ()) //nolint:gosec // the guard stands in for kubectl
		fmt.Fprintln(os.Stderr, "kubectl-guard:", err)
		os.Exit(1)
	}
	var stdin []byte
	if kubectlguard.ReadsStdin(args) {
		var err error
		if stdin, err = io.ReadAll(os.Stdin); err != nil {
			fmt.Fprintln(os.Stderr, "kubectl-guard: read stdin:", err)
			os.Exit(1)
		}
	}
	os.Exit(guard.Run(context.Background(), args, stdin, os.Stdout, os.Stderr))
}
