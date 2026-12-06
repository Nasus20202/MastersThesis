# Validating the truncated and continued adapters

## Summary

Status: **complete** (#28); the outcome awaits the researcher's approval
before it is recorded in the decision log.

Fine-tuned agents inherit their stopping behaviour from the trajectories they
imitate: the whole-trajectory adapters fixed Gemma's early stops but now run
out of turns ([fine-tuning study](../fine-tuning/README.md)). This study asks
whether that behaviour can be steered through the training data, by cutting
each trajectory at its first verified check (truncated) or by adding the
teacher's continuations of attempts that stopped too early (continued). It
also decides, by a rule fixed before any result, whether a variant replaces a
model's D-063 adapter in the final experiment.

- **Shaping the data moves the stopping failure; it does not remove it.**
  The truncated adapters end fewer attempts at the turn limit on all three
  models tested, and stop early, with the repair unfinished, more often by
  about as much. Turn-limit endings against early stops,
  whole-trajectory → truncated: Gemma 4 E2B 27 of 48 → 8 of 24 against 4 of
  48 → 11 of 24; Gemma 4 E4B 14 → 9 of 48 against 2 → 10; Qwen3.5 4B 18 → 9
  against 4 → 12. The models learned to stop sooner, not
  to stop once the repair is verified.
- **No variant replaces its adapter**, so D-063 stands for all four models.
  Every variant measured fails at least one criterion; the truncated variants
  score 0.024 to 0.181 lower than the whole-trajectory adapters.
- **The continued variant cannot be shown to help on any model.** The
  whole-trajectory adapters already stop early in only 2 to 4 of 48 attempts;
  the measured continued adapters add no measurable gain and, on Gemma 4 E4B, cost 0.236.
- **For the thesis:** when to stop is learned as a habit from where the
  demonstrations end, not as a condition the model checks. A runtime check
  answers that state directly; the
  [Harness evaluation](../harness-development-evaluation/README.md) tests one.

## Question

1. Does the truncated adapter end fewer attempts at the turn limit than the
   whole-trajectory adapter of the same model, without a lower mean score?
2. Does the continued adapter stop early, unverified, less often than the
   whole-trajectory adapter, without a lower mean score?
3. Does any variant replace its model's D-063 adapter?

## Method

- **Adapters.** The 8 adapters of #26, trained like the whole-trajectory
  adapters on the Qwen3.5 9B teacher's dataset, for Gemma 4 E2B, Gemma 4 E4B,
  Qwen3.5 4B and Qwen3.5 9B. _Truncated_: each trajectory cut after its first
  successful check that follows the last write, ending with its own final
  report. _Continued_: the whole trajectories plus the teacher's continuations
  of Gemma attempts that stopped below full score. Details in the
  [fine-tuning study](../fine-tuning/README.md#truncated-and-continued-trajectories).
- **Runs.** The frozen prompt agent on the 8 validation scenarios, 3 attempts
  each (24 per run), 50 turns and 1,800 s per attempt, a context window of 65,536 tokens
  (D-064). The whole-trajectory adapters are not rerun: their two 64K runs of
  the fine-tuning study, 48 attempts each, are the comparison.
- **Replacement rule (fixed 2026-12-03).** A variant replaces its model's D-063
  adapter only if (1) it reduces the failure it was trained for compared with
  the whole-trajectory adapter (truncated: turn-limit endings; continued: early
  stops), with a 95% paired bootstrap interval over the 8 scenarios above zero
  (D-049), and (2) its mean score is not lower. If both variants of a model
  qualify, the higher score wins. Otherwise D-063 stands and the variants are
  reported as a result.
- **Which runs can change the outcome.** Before the remaining runs, each
  variant's best case was computed: the variant removes its targeted failure
  completely, and the lower bound of criterion (1)'s interval is read off.

  | Model       | Turn-limit endings, whole-trajectory | Best case, truncated | Early stops, whole-trajectory | Best case, continued |
  | ----------- | -----------------------------------: | -------------------: | ----------------------------: | -------------------: |
  | Gemma 4 E2B |                                27/48 |               +0.354 |                          4/48 |               +0.000 |
  | Gemma 4 E4B |                                14/48 |               +0.125 |                          2/48 |               +0.000 |
  | Qwen3.5 4B  |                                18/48 |               +0.125 |                          4/48 |               +0.021 |
  | Qwen3.5 9B  |                                 6/48 |               +0.021 |                          3/48 |               +0.021 |

  A best case of at most +0.021 is one attempt in one scenario. The continued
  variants and Qwen3.5 9B truncated are therefore not run, and are reported
  from this table (researcher, 2026-12-05). Gemma 4 E2B truncated is not run
  again: a second run would have to score about 0.66, above any run of this
  model, for the pooled mean to reach the adapter's 0.479. Run: Qwen3.5 4B
  truncated twice and Gemma 4 E4B truncated a second time.

- **Timeouts.** Attempts that end with `context deadline exceeded` count as
  failures with score 0 (researcher, 2026-12-04). One Gemma 4 E2B continued
  attempt failed in the benchmark's own setup, before the agent ran; it also
  counts with score 0.
- **Measures.** Per model and variant, runs pooled: macro score, full
  repairs, turn-limit endings, early stops (the agent's own final report with
  less than full marks), timeouts, mean turns. Paired differences per scenario
  with a 95% bootstrap interval over the 8 scenarios (seed 0, 10,000
  resamples). [`results.py`](results.py) computes every table from the raw
  runs.

## Expected results

Written before the remaining runs, from the first Gemma runs and the
whole-trajectory adapters' validation.

| Model       | Variant   | Runs done | Score | Turn limit | Early stops | Whole-trajectory adapter: score, turn limit, early stops |
| ----------- | --------- | --------: | ----: | ---------: | ----------: | -------------------------------------------------------- |
| Gemma 4 E2B | truncated |         1 | 0.299 |       8/24 |       11/24 | 0.479, 27/48, 4/48                                       |
| Gemma 4 E2B | continued |         1 | 0.500 |      12/24 |        1/24 | 0.479, 27/48, 4/48                                       |
| Gemma 4 E4B | truncated |         1 | 0.681 |       4/24 |        4/24 | 0.750, 14/48, 2/48                                       |
| Gemma 4 E4B | continued |         1 | 0.514 |       8/24 |        2/24 | 0.750, 14/48, 2/48                                       |
| Qwen3.5 4B  | truncated |         0 |     – |          – |           – | 0.663, 18/48, 4/48                                       |
| Qwen3.5 4B  | continued |         0 |     – |          – |           – | 0.663, 18/48, 4/48                                       |
| Qwen3.5 9B  | truncated |         0 |     – |          – |           – | 0.878, 6/48, 3/48                                        |
| Qwen3.5 9B  | continued |         0 |     – |          – |           – | 0.878, 6/48, 3/48                                        |

First runs: `run-2026-12-03-22-49-15-319Z`, `run-2026-12-04-00-58-48-832Z`,
`run-2026-12-04-02-50-39-475Z`, `run-2026-12-04-04-18-44-333Z`. Gemma 4 E4B
continued includes 3 timeouts.

- **Continued: no replacement on any model.** Criterion (1) has no room: the
  whole-trajectory adapters stop early in 2 to 4 of 48 attempts. The
  continued adapters are still worth reporting for what they change (Gemma 4
  E4B continued scored 0.236 lower in its first run, with 3 timeouts).
- **Truncated, Gemma 4 E2B: no replacement expected.** A second run would
  have to score about 0.66 for the pooled mean to reach 0.479, above any run
  of this model so far.
- **Truncated, Gemma 4 E4B: open.** Turn-limit endings are in the targeted
  direction; the score gap (−0.069) is within the run-to-run noise.
- **Truncated, Qwen3.5 4B: open; 9B: unlikely.** Qwen3.5 4B's adapter ends
  18 of 48 at the turn limit, room for a measurable drop. Qwen3.5 9B's ends
  only 6 of 48.
- **Most likely overall outcome:** D-063 stands for all four models, with
  Gemma 4 E4B and Qwen3.5 4B truncated as the cases that could change it.
  This is a valid result: cutting or extending the trajectories does not fix
  the stopping failures better than whole trajectories do.

## Results

### Outcomes

| Model       | Adapter          | Runs | Attempts | Score | Full | Turn limit | Early stops | Timeouts | Turns |
| ----------- | ---------------- | ---: | -------: | ----: | ---: | ---------: | ----------: | -------: | ----: |
| Gemma 4 E2B | whole-trajectory |    2 |       48 | 0.479 |   21 |         27 |           4 |        0 |  41.6 |
| Gemma 4 E2B | truncated        |    1 |       24 | 0.299 |    5 |          8 |          11 |        0 |  35.6 |
| Gemma 4 E2B | continued        |    1 |       24 | 0.500 |   11 |         12 |           1 |        0 |  37.8 |
| Gemma 4 E4B | whole-trajectory |    2 |       48 | 0.750 |   35 |         14 |           2 |        0 |  34.7 |
| Gemma 4 E4B | truncated        |    2 |       48 | 0.625 |   29 |          9 |          10 |        0 |  27.9 |
| Gemma 4 E4B | continued        |    1 |       24 | 0.514 |   11 |          8 |           2 |        3 |  34.4 |
| Qwen3.5 4B  | whole-trajectory |    2 |       48 | 0.663 |   29 |         18 |           4 |        0 |  35.5 |
| Qwen3.5 4B  | truncated        |    2 |       48 | 0.639 |   28 |          9 |          12 |        0 |  26.9 |

Score is the macro score over the 8 scenarios; the other columns count
attempts, except turns (mean per attempt).

### Replacement rule

| Model       | Variant   | Targeted failure   | Reduction [95% CI]      | Score, variant − whole-trajectory [95% CI] | Replaces  |
| ----------- | --------- | ------------------ | ----------------------- | ------------------------------------------ | --------- |
| Gemma 4 E2B | truncated | turn-limit endings | +0.229 [+0.062, +0.396] | −0.181 [−0.278, −0.083]                    | no (2)    |
| Gemma 4 E2B | continued | early stops        | +0.042 [−0.104, +0.188] | +0.021 [−0.181, +0.229]                    | no (1)    |
| Gemma 4 E4B | truncated | turn-limit endings | +0.104 [−0.042, +0.292] | −0.125 [−0.271, +0.000]                    | no (1, 2) |
| Gemma 4 E4B | continued | early stops        | −0.042 [−0.167, +0.083] | −0.236 [−0.410, −0.076]                    | no (1, 2) |
| Qwen3.5 4B  | truncated | turn-limit endings | +0.188 [−0.021, +0.396] | −0.024 [−0.229, +0.167]                    | no (1, 2) |

Reduction is the mean over scenarios of the whole-trajectory adapter's share
of attempts with the targeted failure minus the variant's. The numbers in
brackets in the last column name the criteria that fail.

- **Qwen3.5 4B truncated** helps where the whole-trajectory adapter ran out of
  turns: stale-image-ifnotpresent (5 of 6 at the turn limit → 1, score 0.33 →
  0.67), unschedulable-cpu-request (6 → 2, 0.33 → 0.50) and
  antiaffinity-unschedulable (3 → 1, 0.50 → 0.83). It loses about as much on
  container-crash-loop (0.67 → 0.17) and hostpath-fsgroup (0.56 → 0.22), where
  it now stops with the repair unfinished.
- **Gemma 4 E4B continued** has 3 timeouts in one run; without them its score
  would still be below the whole-trajectory adapter's.

## Conclusions

- D-063 stands for all four models: the final experiment's fine-tuned
  condition keeps the whole-trajectory adapters. Recording this in the
  decision log waits for the researcher's approval.
- Which part of a demonstration the model imitates changes when it stops, in
  a predictable direction: shorter demonstrations, earlier stops. It does not
  teach the model to stop at the right point, the verified repair, which is
  the behaviour the benchmark rewards. This is a limit of fine-tuning on
  trajectories for this failure, not a defect of the variants.
- The negative result narrows where stopping can be fixed: not in the
  training data of small models, but in the loop around them.

## Limitations

- 8 validation scenarios: one scenario moves a macro score by 0.125.
- The variants ran on other GPUs than the whole-trajectory adapters, with the
  same model files and context window; scores are compared across them, run
  times are not.
- "Early stops" stands in for the stopping study's measure of final reports on
  an unverified repair.
- The variants not run are reported from their best case, not measured.
- Only the Qwen3.5 9B teacher's data was varied (#26).

## Evidence

| Run                            | Adapter               | Attempts |
| ------------------------------ | --------------------- | -------: |
| `run-2026-12-03-22-49-15-319Z` | Gemma 4 E2B truncated |       24 |
| `run-2026-12-04-00-58-48-832Z` | Gemma 4 E2B continued |       24 |
| `run-2026-12-04-02-50-39-475Z` | Gemma 4 E4B truncated |       24 |
| `run-2026-12-04-04-18-44-333Z` | Gemma 4 E4B continued |       24 |
| `run-2026-12-05-21-57-55-772Z` | Qwen3.5 4B truncated  |       24 |
| `run-2026-12-05-22-01-30-254Z` | Qwen3.5 4B truncated  |       24 |
| `run-2026-12-06-00-12-59-920Z` | Gemma 4 E4B truncated |       24 |

Raw runs are in [`raw/benchmark/`](raw/benchmark/). The whole-trajectory adapters' runs
are in the [fine-tuning study](../fine-tuning/README.md) (`CONTEXT_RUNS` and
`CONTEXT_SECOND_RUNS` of its `results.py`).
