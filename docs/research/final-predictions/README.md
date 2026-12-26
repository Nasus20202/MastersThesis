# Final experiment predictions

## Purpose

This document records the researcher's expectations and decision rules for the
final experiment on the 24 held-out scenarios (#362), written from development
evidence alone before the protocol freeze (#29) and before any held-out attempt
is run (#30). The freeze protocol in #29 records the commit hash of this file.

The final analysis (#31) reports both the
[original thesis hypothesis](../../research-design.md#hypothesis) and the
post-development predictions below, keeping them identifiable separately,
including any step of the original order that does not hold.

## Original thesis hypothesis

From [research-design.md](../../research-design.md#hypothesis):

- Expected condition order: `baseline < prompt < {skill, RAG} < harness`.
- No order is assumed between `skill` and `RAG`.
- `fine-tuning` is compared with `prompt` without an assumed direction.

## Post-development predictions

Based on the [development summary](../development-summary/README.md) and
[development suite](../kaggle-development-suite/README.md) (22 December 2026).
All predictions apply to the 24 held-out scenarios (five repetitions per
scenario, D-044, D-045) using the Qwen3.5 9B teacher's LoRA adapters for
fine-tuning (D-063).

### Legend

Every cell in the RQ1 tables uses one of the five labels below. Single-condition
intervals (`[CI low, CI high]`) are wide on 24 scenarios because scenario
difficulty spans 0 to 1, whereas paired per-scenario differences (D-049) cancel
scenario difficulty and have tighter intervals (roughly ±0.04 to ±0.055 on the
four-model mean).

| Label                       | Expected effect                                                                                       | Expected 95% bootstrap intervals (D-049)                                                                                                                     |
| --------------------------- | ----------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Strong gain (separated)** | Large improvement where cumulative or behavioural gains stack (roughly +0.25 or more)                 | Paired difference wholly above zero (`Δ CI low > 0`) **and** non-overlapping single-condition intervals (`new CI low > old CI high`, i.e. new min > old max) |
| **Clear gain**              | Meaningful improvement driven by the adaptation (roughly +0.08 to +0.25)                              | Paired difference wholly above zero (`Δ CI low > 0`); single-condition intervals may still overlap across scenarios                                          |
| **Small gain**              | Modest positive effect (roughly +0.03 to +0.10), or a strong model with limited headroom near ceiling | Positive point estimate expected, but the paired 95% interval on 24 scenarios may cross zero (`unresolved`)                                                  |
| **Little change**           | Near-zero effect (added knowledge not used, or bottleneck unchanged)                                  | Paired 95% interval expected to straddle zero (does not establish equivalence; contradicted if the interval excludes zero)                                   |
| **Open**                    | No directional prediction                                                                             | Reported with observed paired difference and 95% interval                                                                                                    |

Tags marked **★** state a comparative ranking claim (for example, which step or
model gains most), checked directly by a paired difference-of-differences
interval (see Decision rules).

### RQ1 — Incident repair effectiveness (macro score)

Comparisons are split into two tables: **total gain over baseline** (answering
RQ1 directly and capturing cumulative gains when several small incremental steps
add up) and **incremental gain over each method's direct reference** (testing
the hypothesis steps and isolating what each added layer contributes).

#### Total gain over baseline

| Comparison             | Gemma 4 E2B                                          | Gemma 4 E4B                                          | Qwen3.5 4B | Qwen3.5 9B | Mean across models                                 |
| ---------------------- | ---------------------------------------------------- | ---------------------------------------------------- | ---------- | ---------- | -------------------------------------------------- |
| Prompt − baseline      | Clear gain                                           | Clear gain                                           | Small gain | Small gain | Clear gain (★ largest single-step gain)            |
| Skill − baseline       | Clear gain                                           | Clear gain                                           | Small gain | Small gain | Clear gain (similar to prompt)                     |
| RAG − baseline         | Clear gain                                           | Clear gain                                           | Small gain | Small gain | Clear gain (similar to prompt)                     |
| Harness − baseline     | Clear gain                                           | **Strong gain (separated)** (★ largest Harness gain) | Small gain | Small gain | Clear gain (largest non-fine-tuned, driven by E4B) |
| Fine-tuning − baseline | **Strong gain (separated)** (★ largest overall gain) | **Strong gain (separated)**                          | Small gain | Small gain | Clear gain (driven by Gemma)                       |

#### Incremental gain over direct reference

| Comparison           | Gemma 4 E2B                             | Gemma 4 E4B                         | Qwen3.5 4B    | Qwen3.5 9B    | Mean across models                      |
| -------------------- | --------------------------------------- | ----------------------------------- | ------------- | ------------- | --------------------------------------- |
| Prompt − baseline    | Clear gain                              | Clear gain                          | Small gain    | Small gain    | Clear gain (★ largest single-step gain) |
| Skill − prompt       | Little change                           | Little change                       | Little change | Little change | Little change                           |
| RAG − prompt         | Little change                           | Little change                       | Little change | Little change | Little change                           |
| Harness − skill      | Little change                           | Clear gain (★ largest Harness gain) | Little change | Little change | Small gain (driven by E4B)              |
| Harness − RAG        | Little change                           | Clear gain (★ largest Harness gain) | Little change | Little change | Small gain (driven by E4B)              |
| Fine-tuning − prompt | Clear gain (★ largest fine-tuning gain) | Clear gain                          | Small gain    | Small gain    | Clear gain (driven by Gemma)            |
| Skill − RAG          | Open                                    | Open                                | Open          | Open          | Open                                    |

- **Cumulative vs incremental effects.** Even when individual incremental steps
  (`Skill − prompt`, `RAG − prompt`, `Harness − skill`, `Harness − RAG`) are
  small or within noise on their own, stacking them on top of the prompt can
  still produce a clear or separated gain over `baseline`. Reporting both tables
  separates what an adaptation achieves end-to-end from what its added mechanism
  contributes beyond the simpler condition it extends.
- **Prompt.** A short instruction to diagnose, repair and verify raised the
  score clearly on both Gemma models in development (+0.12 on E2B, +0.16 on E4B)
  and modestly on Qwen (+0.07 on 4B, +0.02 on 9B near ceiling), yielding a clear
  four-model mean gain (+0.09). Expect a similar pattern on held-out incidents:
  individual Qwen intervals may cross zero while the four-model mean stays above
  zero.
- **Skill and RAG.** Skills organise troubleshooting procedures and reference
  material; RAG lets the model search documentation. In development the models
  often already had the knowledge and struggled to apply it, so both stayed near
  `prompt` while remaining clearly above `baseline` on the four-model mean. The
  held-out comparison evaluates the whole RAG condition, including the search
  paragraph and `search_docs` tool.
- **Harness.** Gemma 4 E4B often knows the fix but stops before verifying it,
  so the check before finishing can point it back to unfinished work. Gemma 4
  E2B may still struggle to find the fix, and the Qwen3.5 models often reach
  the turn limit before triggering the check. Against `baseline`, Harness stacks
  the prompt and mechanism gains on E4B (development: 0.54 → 0.83), where
  non-overlapping single-condition intervals are expected.
- **Fine-tuning.** Against `baseline`, fine-tuning stacks the prompt instruction
  with the adapter's added persistence on both Gemma models (E2B development:
  +0.12 from prompt and +0.25 from fine-tuning; E4B: +0.16 and +0.11), where
  non-overlapping single-condition intervals are expected.

### RQ2 — Complete repairs (full-success rate)

- Fine-tuned Gemma models should persist longer, verify more often and finish
  more full repairs than under the base `prompt` condition (`Clear gain` on E2B
  and E4B; `Strong gain (separated)` against `baseline`).
- Expect a larger increase in full-repair rate on Gemma 4 E2B than on Gemma 4
  E4B, because E2B stopped early more often in development.
- Partial repairs (attempts with `0 < score < 1`) are reported alongside
  full-repair rates.

### RQ3 — Consistency across repetitions

- **Open (no directional prediction).** For each model and condition, report the
  count and share of held-out scenarios fully repaired on all five attempts
  (`5/5`), on some attempts (`1–4/5`), and on none (`0/5`), alongside the
  overall full-repair rate. A higher macro score can coexist with an unchanged
  count of scenarios solved on every attempt.

### RQ4 — Cost (tokens, tool calls and time)

- Expect higher processed token use for both fine-tuned Gemma models than under
  the base `prompt` condition.
- Expect slightly fewer tool calls per attempt for both fine-tuned Qwen3.5
  models than under the base `prompt` condition.
- Inference time (from `llama.cpp` per-response prefill and decode timings,
  compared only within one hardware type) and processed tokens are reported
  per attempt alongside tool calls and score; training cost is reported
  separately (D-055). Fewer tool calls alone do not establish a time saving.
  How to weigh time and tokens against repair gains is decided during analysis
  in #31.

## Decision rules

Every comparison on the 24 held-out scenarios uses the per-scenario mean across
the five repetitions as the unit of analysis, paired per scenario with a 95%
percentile bootstrap confidence interval over scenarios (10,000 seeded
resamples, D-049). The mean across models averages the four models'
per-scenario differences before resampling.

### Core rules

- **Strong gain (separated):**
  - **Fully supported** when the paired 95% interval lies wholly above zero
    (`Δ CI low > 0`) **and** the single-condition 95% intervals do not overlap
    (`new CI low > old CI high`).
  - **Partially supported (paired only)** when `Δ CI low > 0` holds but the
    single-condition intervals overlap.
  - **Unresolved** when the paired 95% interval contains zero; **contradicted**
    when it lies wholly below zero.
- **Clear gain / Small gain / directional cost predictions** (macro score,
  full-repair rate, processed tokens, tool calls):
  - **Supported** when the paired 95% interval lies wholly on the predicted side
    of zero (wholly above zero for a gain; wholly below zero for a reduction).
  - **Contradicted** when the paired 95% interval lies wholly on the opposite
    side of zero.
  - **Unresolved** when the paired 95% interval contains zero; report as "no
    clear difference", never as "no effect" (for `Small gain`, this is an
    expected outcome on a single model with 24 scenarios).
- **Original Harness step (`{skill, RAG} < harness`):** Check `Harness − skill`
  and `Harness − RAG` separately. The original hypothesis step is supported
  only when both 95% intervals lie wholly above zero.
- **Little change:** Report the paired difference and its 95% interval. An
  interval containing zero does not establish equivalence.
  - **Contradicted** when the paired 95% interval excludes zero.
  - **Unresolved** when the paired 95% interval contains zero while still
    spanning practically meaningful gains or losses.
- **Open (`Skill − RAG`, RQ3 consistency):** Kept descriptive (no pass/fail
  rule).

### Approved analysis definitions (#362, #31, #128)

Approved by the researcher on 2026-12-26 before the #29 freeze tag:

1. **Primary vs descriptive comparisons and multiplicity:** The ten directional
   macro-score comparisons on the four-model mean (five vs `baseline` for RQ1,
   plus five incremental steps over `prompt`/`skill`/`RAG`, with
   `Prompt − baseline` shared) are primary. Per-model intervals and
   `Skill − RAG` are descriptive. No multiple-comparison adjustment is applied.
2. **Ranking and ★ claims:** Assess comparative claims — `Prompt − baseline` as
   the largest single-step gain, `Fine-tuning − prompt` largest on Gemma 4 E2B,
   `Harness` largest on Gemma 4 E4B, `Fine-tuning − baseline` largest overall on
   Gemma 4 E2B, and larger full-repair gain on Gemma 4 E2B than E4B — by
   computing a direct paired difference-of-differences 95% bootstrap interval
   across the 24 held-out scenarios (for example
   `(E2B_ft − E2B_prompt) − (E4B_ft − E4B_prompt)`), rather than comparing
   whether one interval excludes zero and another does not.
3. **Qualitative `Little change` rule:** `Little change` is judged
   qualitatively without a fixed numeric equivalence band — contradicted if the
   paired 95% interval excludes zero, otherwise unresolved with the observed
   interval bounds reported so the largest effect compatible with the data is
   visible.
4. **Partial repairs and single-condition intervals:** A partial repair is an
   attempt with `0 < score < 1`. The main results table includes 95% bootstrap
   intervals on single-condition macro scores and full-repair rates (#128),
   which are also used to evaluate `Strong gain (separated)`.

## Scope and pre-run status

- The Harness development study compared the Harness with its mechanisms
  disabled (ablation); the final experiment compares it with `skill` and `RAG`.
  Harness vs ablation and fine-tuned Harness vs fine-tuned prompt remain
  development comparisons unless explicitly added in #29.
- **Pre-run verification:** No held-out attempt has been run as of this commit
  (confirmed against the repository and #30).
