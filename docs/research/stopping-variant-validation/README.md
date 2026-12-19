# Validating the truncated and continued adapters

## Summary

Status: complete; the outcome awaits the researcher's approval before it is recorded in
the decision log.

Fine-tuned agents inherit their stopping behaviour from the trajectories they imitate.
The whole-trajectory adapters fixed Gemma's early stops but now run out of turns
([fine-tuning study](../fine-tuning/README.md)). This study tests whether shaping the
training data can steer that behaviour. A _truncated_ variant cuts each trajectory at its
first verified check. A _continued_ variant adds the teacher's continuations of attempts
that stopped too early.

- **Shaping the data moves the failure; it does not remove it.** Truncated adapters run
  out of turns less often, but stop early more often by about as much. Gemma 4 E2B went
  from 27 of 48 turn-limit endings to 8 of 24, while early stops rose from 4 of 48 to
  11 of 24. The models learned to stop sooner, not to stop once the repair is verified.
- **No variant replaces its whole-trajectory adapter.** Every variant fails at least one
  criterion of the replacement rule. The truncated variants score 0.02 to 0.18 below the
  whole-trajectory adapters.
- **The continued variant shows no measurable gain on any model.** The whole-trajectory
  adapters already stop early in only 2 to 4 of 48 attempts, so there is little to fix. On
  Gemma 4 E4B the continued variant cost 0.24.
- **For the thesis:** when to stop is learned as a habit from where the demonstrations end,
  not as a condition the model checks. A runtime check answers that state directly, and the
  [Harness evaluation](../harness-development-evaluation/README.md) tests one.

## Questions

1. Does the truncated adapter end fewer attempts at the turn limit than the
   whole-trajectory adapter, without a lower mean score?
2. Does the continued adapter stop early, unverified, less often, without a lower mean score?
3. Does any variant replace its model's adapter?

## Method

- **Adapters.** Eight adapters, trained like the whole-trajectory adapters on the Qwen3.5
  9B teacher's dataset, for Gemma 4 E2B, Gemma 4 E4B, Qwen3.5 4B and Qwen3.5 9B. The
  construction of each variant is described in the
  [fine-tuning study](../fine-tuning/README.md#truncated-and-continued-trajectories).
- **Runs.** The frozen prompt agent on the 8 validation scenarios, 3 attempts each. The
  whole-trajectory adapters were not rerun; the 64K runs of the fine-tuning study serve as
  their comparison.
- **Replacement rule (fixed before any result).** A variant replaces its model's adapter
  only if it reduces the failure it targets, with a 95% paired bootstrap interval above
  zero, and its mean score is not lower. If both variants qualify, the higher score wins.
  Otherwise the existing adapter stands.
- **Runs not done.** Before the remaining runs, each variant's best case was computed: the
  variant removes its targeted failure completely. The continued variants have a best case
  of at most one attempt in one scenario, so they were not run. Gemma 4 E2B truncated was
  not run again, because a second run would need to score about 0.66 to pull the pooled
  mean up to the adapter's 0.48. Qwen3.5 4B truncated and Gemma 4 E4B truncated were run again.
- **Timeouts.** Attempts that hit `context deadline exceeded` count as failures with score 0.
- **Measures.** Macro score, full repairs, turn-limit endings, early stops (the agent's own
  final report with less than full marks), timeouts and mean turns, with runs pooled.
  Per-scenario paired differences use 95% bootstrap intervals over the 8 scenarios, from the
  benchmark's `analyze` (D-049).

## Results

### Outcomes

Score is macro over 8 scenarios. The other columns count attempts.

| Model       | Adapter          | Attempts | Score | Full | Turn limit | Early stops |
| ----------- | ---------------- | -------: | ----: | ---: | ---------: | ----------: |
| Gemma 4 E2B | whole-trajectory |       48 |  0.48 |   21 |         27 |           4 |
| Gemma 4 E2B | truncated        |       24 |  0.30 |    5 |          8 |          11 |
| Gemma 4 E2B | continued        |       23 |  0.50 |   11 |         12 |           1 |
| Gemma 4 E4B | whole-trajectory |       48 |  0.75 |   35 |         14 |           2 |
| Gemma 4 E4B | truncated        |       48 |  0.63 |   29 |          9 |          10 |
| Gemma 4 E4B | continued        |       24 |  0.51 |   11 |          8 |           2 |
| Qwen3.5 4B  | whole-trajectory |       48 |  0.66 |   29 |         18 |           4 |
| Qwen3.5 4B  | truncated        |       48 |  0.64 |   28 |          9 |          12 |

One continued Gemma 4 E2B attempt is left out: its scenario setup failed before the agent
ran. The continued Gemma 4 E4B run includes 3 timeouts. Its score would still trail the
whole-trajectory adapter without them.

The Qwen3.5 9B variants were not run, as described above.

### Replacement rule

| Model       | Variant   | Targeted failure   |     Reduction in failure share | Score change vs whole-trajectory | Replaces?                      |
| ----------- | --------- | ------------------ | -----------------------------: | -------------------------------: | ------------------------------ |
| Gemma 4 E2B | truncated | turn-limit endings | +0.23 (interval clear of zero) |      −0.18 (interval below zero) | No: score fails                |
| Gemma 4 E2B | continued | early stops        |  +0.04 (interval crosses zero) |    +0.02 (interval crosses zero) | No: no reduction               |
| Gemma 4 E4B | truncated | turn-limit endings |  +0.10 (interval crosses zero) |    −0.13 (interval crosses zero) | No: no reduction               |
| Gemma 4 E4B | continued | early stops        |  −0.04 (interval crosses zero) |      −0.24 (interval below zero) | No: failure rises, score falls |
| Qwen3.5 4B  | truncated | turn-limit endings |  +0.19 (interval crosses zero) |    −0.02 (interval crosses zero) | No: no reduction               |

The Gemma 4 E2B truncated variant is the only one that reduces its targeted failure with
a clear interval. It still fails because its score is lower.

### Qualitative differences

- **Qwen3.5 4B truncated** helped on the scenarios where the whole-trajectory adapter ran
  out of turns (stale-image-ifnotpresent, unschedulable-cpu-request, antiaffinity-unschedulable).
  It lost ground where it now stops with the repair unfinished (container-crash-loop,
  hostpath-fsgroup).

## Conclusions

- The existing whole-trajectory adapters stand for all four models. Recording this in the
  decision log waits for the researcher's approval.
- Which part of a demonstration the model imitates changes when it stops, in a predictable
  direction: shorter demonstrations, earlier stops. It does not teach the model to stop at
  the verified repair, which is what the benchmark rewards. This is a limit of fine-tuning
  on trajectories for this failure, not a defect of the variants.
- The negative result narrows where stopping can be fixed: not in the training data of
  small models, but in the loop around them.

## Limitations

- Eight validation scenarios: one scenario can move a macro score by 0.13.
- The variants ran on other GPUs than the whole-trajectory adapters. Scores are compared
  across them; run times are not.
- "Early stops" stands in for the stopping study's measure of final reports on an
  unverified repair.
- Variants not run are reported from their best case, not measured.
- Only the Qwen3.5 9B teacher's data was varied.

## Evidence

[`results.py`](results.py) computes every table from the raw runs in
[`raw/benchmark/`](raw/benchmark/). The whole-trajectory adapters' runs are in the
[fine-tuning study](../fine-tuning/README.md).
