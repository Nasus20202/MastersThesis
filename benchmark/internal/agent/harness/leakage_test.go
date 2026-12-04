package harness

import (
	"os/exec"
	"strings"
	"testing"

	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"
)

// The mechanisms may tell the model only what it could see itself in the
// cluster, never the scenario's fault, its validation checks or its grading
// (#34). The simplest way to guarantee that is that this package cannot load
// those files at all: it must not import, even through another package, the
// packages that read scenarios, run validation or store results. This test
// lists every package the harness is built from and fails if one of them is
// such a package.
func TestHarnessCannotReachScenarioValidationOrGradingCode(t *testing.T) {
	output, err := exec.CommandContext(t.Context(), "go", "list", "-deps", ".").Output()
	require.NoError(t, err)
	for _, dependency := range strings.Fields(string(output)) {
		for _, forbidden := range []string{"/internal/scenario", "/internal/validation", "/internal/orchestration", "/internal/results"} {
			assert.NotContains(t, dependency, forbidden)
		}
	}
}
