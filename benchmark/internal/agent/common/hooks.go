package common

import (
	"context"
	"maps"
	"sync"
	"time"
)

// Hooks change the loop for the Harness condition (D-048). The zero value
// leaves the loop exactly as the other conditions run it.
type Hooks struct {
	// Start runs once, after the scenario's setup and before the first model call.
	Start func(time.Time)
	// BeforeStop runs when the model stops while turns remain. Non-empty text
	// is sent as a user message and the attempt continues.
	BeforeStop func(context.Context) string
	// Recorder collects every mechanism firing into Result.Harness.
	Recorder *Recorder
}

// Firing is one intervention of a Harness mechanism: the turn it belongs to
// and the exact text the model received.
type Firing struct {
	Mechanism string `json:"mechanism"`
	Turn      int    `json:"turn"`
	Text      string `json:"text"`
}

// MechanismEvidence counts and lists the firings of one attempt.
type MechanismEvidence struct {
	Counts  map[string]int `json:"counts"`
	Firings []Firing       `json:"firings"`
}

// Recorder collects the mechanism firings of one attempt.
type Recorder struct {
	mu       sync.Mutex
	evidence MechanismEvidence
}

// NewRecorder counts the given mechanisms from zero, so unfired ones are recorded.
func NewRecorder(mechanisms ...string) *Recorder {
	counts := make(map[string]int, len(mechanisms))
	for _, mechanism := range mechanisms {
		counts[mechanism] = 0
	}
	return &Recorder{evidence: MechanismEvidence{Counts: counts, Firings: []Firing{}}}
}

// Fire records one firing in the turn carried by ctx.
func (r *Recorder) Fire(ctx context.Context, mechanism, text string) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.evidence.Counts[mechanism]++
	r.evidence.Firings = append(r.evidence.Firings, Firing{Mechanism: mechanism, Turn: TurnFrom(ctx), Text: text})
}

func (r *Recorder) Firings() []Firing {
	return r.snapshot().Firings
}

func (r *Recorder) snapshot() *MechanismEvidence {
	r.mu.Lock()
	defer r.mu.Unlock()
	counts := make(map[string]int, len(r.evidence.Counts))
	maps.Copy(counts, r.evidence.Counts)
	return &MechanismEvidence{Counts: counts, Firings: append([]Firing{}, r.evidence.Firings...)}
}

type turnKey struct{}

// TurnFrom returns the model turn a tool call or hook runs in, or 0.
func TurnFrom(ctx context.Context) int {
	turn, _ := ctx.Value(turnKey{}).(int)
	return turn
}

func withTurn(ctx context.Context, turn int) context.Context {
	return context.WithValue(ctx, turnKey{}, turn)
}
