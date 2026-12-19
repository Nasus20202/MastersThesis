# Harness development evaluation

## Summary

Status: complete; the Harness is frozen as specified, pending the researcher's approval
of the final experiment.

The Harness adds six mechanisms to the skill and retrieval agents. The one that matters
is a check before finishing: when the model tries to stop, it is shown the cluster's
remaining warnings. This study compares the Harness with its ablation (the same agent
with all six mechanisms off) on 46 development scenarios and four models.

- **The Harness helps when the model knows the fix but stops too early.** On Gemma 4 E4B
  it scores 0.83 against 0.68 for the ablation (+0.16, interval +0.03 to +0.29). Early
  stops halve, from 18 to 9 of 46. The check fires in 20 attempts, and the model goes on
  to a full repair in 15 of them. This is the only model where the gain is clear, and it
  rests on one run per condition.
- **It does not help a model that cannot find the fix.** On Gemma 4 E2B the check fires in
  27 attempts, but only 8 end in a full repair. The model stops again in the other 19.
  The difference from the ablation is −0.04, and the interval crosses zero.
- **It does little for models that run out of turns.** On the Qwen3.5 models most failures
  hit the turn limit before the check is reached. The gains are +0.01 (4B) and +0.04 (9B),
  both with intervals that cross zero.
- **Averaged over the four models, the effect is +0.04 and not significant.**
- **The cost is real.** Each attempt takes 2 to 7 more turns and 35,000 to 83,000 more
  tokens than the ablation, and 14 to 89% more time.
- **Fine-tuned adapters do worse inside the Harness.** On 8 validation scenarios, Gemma 4
  E2B drops by 0.22 and E4B by 0.08 (the E4B interval crosses zero). Fine-tuning already
  removed the early stops the Harness addresses, and the adapters run into the turn limit
  instead.

In short, the Harness corrects a model's behaviour, not its missing knowledge. Expect a
gain on Gemma 4 E4B in the final experiment and little elsewhere.

## Questions

1. Do the six mechanisms help, compared with the ablation, on each model and on average?
2. How does the Harness compare with the skill and RAG agents from the
   [development suite](../kaggle-development-suite/README.md)?
3. How often does each mechanism fire, and what does the model do next?
4. How much of the gain falls on readiness-graded criteria, which the check also targets?
5. What does the Harness cost in turns, tokens, context and time?

## Method

- **Conditions.** The Harness is the frozen skill prompt, a retrieval paragraph, the
  `search_docs` tool and mechanisms A to F. The ablation uses the same prompt and retrieval
  with all six mechanisms switched off, so the two differ only in the mechanisms.
- **Reference.** The skill and RAG agents from the development suite, one attempt per
  scenario, not rerun. They used half the context window (32,768 tokens) and other GPUs,
  so comparisons with them mix the mechanisms with those differences. Only the comparison
  with the ablation isolates the mechanisms.
- **Runs.** Four models, 46 development scenarios, one attempt per scenario and condition:
  368 attempts each for the Harness and the ablation. Limits are 50 turns, 100 tool calls,
  60 seconds per tool call and 1,800 seconds per attempt, with a 65,536-token context window.
  Attempts that hit `context deadline exceeded` count as failures with score 0.
- **No tuning.** Mechanisms were not tuned on these runs. Defects (wrong trigger, wrong
  text, crashes) were fixed and the affected runs repeated. A mechanism that works as
  specified but does not help was kept.
- **Adapter check.** The fine-tuned Gemma 4 E2B and E4B adapters ran in the Harness on the
  8 validation scenarios, 3 attempts each. Those adapters were trained on the other 38
  development scenarios, so only these 8 are clean. The comparison is with the same
  adapters under the prompt agent, from the [fine-tuning study](../fine-tuning/README.md).
- **Measures.** Macro score, full repairs, early stops, turn-limit endings, and per-scenario
  paired differences with 95% bootstrap intervals from the benchmark's `analyze` (D-049). Firings of each mechanism are counted
  per attempt.

## Expected results

Written before the runs, from the earlier studies and a two-scenario smoke test per model.

- The largest effect was expected from the check on the Gemma models, which often stop
  with an unverified repair. The gain was expected on readiness-graded scenarios.
- Little change was expected on the Qwen3.5 models, whose failure is running out of turns.
- The Harness was expected to cost turns and context.
- The Harness − ablation difference was expected to be small enough to sit within noise,
  so only an effect of about 0.1 or more on one model, or a consistent sign across models,
  could show.

The Gemma 4 E4B result matches the expectation. The E2B result does not: the check fires,
but the model has no repair to finish.

## Results

### Outcomes

Score is macro over 46 scenarios. The other columns count attempts (out of 46).

| Model       | Condition | Score | Full | Early stops | Turn limit |
| ----------- | --------- | ----: | ---: | ----------: | ---------: |
| Gemma 4 E2B | Harness   |  0.47 |   19 |          27 |          0 |
| Gemma 4 E2B | ablation  |  0.51 |   21 |          25 |          0 |
| Gemma 4 E4B | Harness   |  0.83 |   37 |           9 |          0 |
| Gemma 4 E4B | ablation  |  0.68 |   28 |          18 |          0 |
| Qwen3.5 4B  | Harness   |  0.84 |   37 |           0 |         22 |
| Qwen3.5 4B  | ablation  |  0.82 |   37 |           1 |         19 |
| Qwen3.5 9B  | Harness   |  0.91 |   41 |           2 |         13 |
| Qwen3.5 9B  | ablation  |  0.87 |   38 |           5 |          8 |

For reference, the development suite's skill and RAG agents scored 0.42 and 0.43 on Gemma
4 E2B, 0.69 and 0.68 on Gemma 4 E4B, 0.84 and 0.82 on Qwen3.5 4B, and 0.95 and 0.97 on
Qwen3.5 9B. Their context window and GPUs differed, as noted under Method.

### Effect of the mechanisms

| Model            | Harness − ablation (mean difference, 95% interval) |
| ---------------- | -------------------------------------------------- |
| Gemma 4 E2B      | −0.04 (−0.18 to +0.09)                             |
| Gemma 4 E4B      | +0.16 (+0.03 to +0.29)                             |
| Qwen3.5 4B       | +0.01 (−0.11 to +0.13)                             |
| Qwen3.5 9B       | +0.04 (−0.03 to +0.11)                             |
| Mean over models | +0.04 (−0.01 to +0.10)                             |

The only interval that excludes zero is Gemma 4 E4B.

On Qwen3.5 9B the reference agents score above the ablation, by 0.08 for the skill agent
and 0.10 for RAG. The mechanisms win back about 0.04 of that gap, and the Harness's
extra turns push more attempts to the turn limit.

### What the check does

| Model       | Attempts where the check fires | Full repair after the check | Stops again after the check |
| ----------- | -----------------------------: | --------------------------: | --------------------------: |
| Gemma 4 E2B |                             27 |                           8 |                          19 |
| Gemma 4 E4B |                             20 |                          15 |                           5 |
| Qwen3.5 4B  |                             12 |                          12 |                           0 |
| Qwen3.5 9B  |                             16 |                          16 |                           0 |

Once the check fires, the Qwen models always go on to a full repair. The question is
whether they reach it at all. Most of their failures run out of turns first.

The other mechanisms matter less:

- **Dry-run (C)** fires about once per Gemma attempt and cuts failed changes (writing
  `kubectl` commands that fail) on the Qwen models (4B from 1.59 to 0.76, 9B from 0.76 to 0.65). It does not change the score.
- **Patch validation (B) and the loop notice (F)** almost never fire, at most 0.07 per
  attempt.
- **Rollout wait (D) and inspect (E)** fire less than 1.7 times per attempt. They add tool
  calls, not score.

### Readiness and other criteria

On Gemma 4 E4B the gain falls on both readiness criteria (0.72 to 0.84) and the other
criteria (0.64 to 0.82). Continuing after the check completes the whole repair, not only
the rollout.

### Cost

| Model       | Extra turns per attempt | Extra tokens per attempt |
| ----------- | ----------------------: | -----------------------: |
| Gemma 4 E2B |                    +3.3 |                  +35,000 |
| Gemma 4 E4B |                    +3.0 |                  +45,000 |
| Qwen3.5 4B  |                    +2.2 |                  +42,000 |
| Qwen3.5 9B  |                    +7.2 |                  +83,000 |

Time per attempt rose by 14 to 89% across models. Peak context stayed below 36,000
tokens, so the 48,000-token revisit was not needed.

### Fine-tuned adapters in the Harness

Eight validation scenarios, prompt agent (48 attempts) against Harness (24 attempts).

| Model       | Weights    | Agent   | Score | Early stops | Turn limit |
| ----------- | ---------- | ------- | ----: | ----------: | ---------: |
| Gemma 4 E2B | fine-tuned | prompt  |  0.48 |           4 |         27 |
| Gemma 4 E2B | fine-tuned | Harness |  0.26 |           2 |         18 |
| Gemma 4 E4B | fine-tuned | prompt  |  0.75 |           2 |         14 |
| Gemma 4 E4B | fine-tuned | Harness |  0.67 |           1 |          8 |

The base model's Harness run (8 attempts) is too small to compare directly. Both methods
cut the base Gemma's early stops, so the combination has little left to add. The adapters
were trained on the prompt agent's tools. In the Harness, the fine-tuned Gemma 4 E2B calls
`inspect` 3.9 times per attempt and ends 18 of 24 attempts at the turn limit.

## Conclusions

- **The Harness is frozen as specified.** No mechanism showed a defect, and a mechanism
  that works but does not help stays.
- **A runtime check fixes a behaviour that prompts and training data could not.** Gemma's
  premature final answers resisted every prompt wording
  ([stopping-rule study](../stopping-rule/README.md)), and changing the training
  trajectories only moved them ([stopping-variant validation](../stopping-variant-validation/README.md)).
  Showing the model the cluster's state when it stops fixes them, when the model has the
  knowledge to act on it.
- **Fine-tuned models stay with the prompt agent in the final experiment.** In the Harness
  they score lower on both models tested. Recording this waits for the researcher's approval.

## Limitations

- One attempt per scenario. Single runs of one agent can differ by up to 0.19 macro. The
  one clear effect (Gemma 4 E4B) rests on one run per condition.
- The skill and RAG reference ran with half the context window on other GPUs, so only the
  comparison with the ablation isolates the mechanisms.
- The check overlaps with the readiness criteria. Limit criteria (least privilege, taints,
  configuration values) get no signal from it.
- The mechanisms were specified from the development scenarios. Their effect on held-out
  scenarios is measured only in the final experiment.
- The adapter check covers 8 scenarios and two models.

## Evidence

[`results.py`](results.py) computes every table from the raw runs in
[`raw/benchmark/`](raw/benchmark/) and from the development suite's skill and RAG runs. The
run IDs for each condition are listed in `results.py`. The mechanisms are specified in
[benchmark.md](../../benchmark.md#harness-specification).
