package harness

import (
	"os/exec"
	"strings"
	"testing"

	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"
)

// The mechanisms must not read scenario, validation or grading data (#34).
// They see the cluster only through the agent's own sandbox, so the package
// must not depend, even indirectly, on the packages that load that data.
func TestHarnessDoesNotDependOnScenarioOrGradingPackages(t *testing.T) {
	output, err := exec.CommandContext(t.Context(), "go", "list", "-deps", ".").Output()
	require.NoError(t, err)
	for _, dependency := range strings.Fields(string(output)) {
		for _, forbidden := range []string{"/internal/scenario", "/internal/validation", "/internal/orchestration", "/internal/results"} {
			assert.NotContains(t, dependency, forbidden)
		}
	}
}
