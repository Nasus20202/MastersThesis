# Harness development evaluation

## Summary

Status: **complete** (#35); freezing the Harness for the final experiment
awaits the researcher's approval.

The Harness is the thesis's answer to the agent failures the earlier studies
measured: it combines the skill and retrieval agents and adds six
scenario-independent mechanisms, among them a check before finishing that
shows the model the cluster's warnings when it tries to stop (D-048, D-067 to
D-071). This study tests, on the 46 development scenarios and four models,
whether those mechanisms help, by comparing the Harness with its ablation
(the same agent with all six off), and how both compare with the skill and RAG
agents of the [development suite](../kaggle-development-suite/README.md).

- **The Harness helps exactly where the model knows the repair but stops too
  early.** Gemma 4 E4B: 0.833 against 0.676 for the ablation, +0.158 [+0.027,
  +0.295]. Early stops halve (18 → 9 of 46); when the check before finishing
  fires, the model goes on to a full repair in 15 of 20 attempts. The
  ablation scores like the skill and RAG agents, so the gain is the
  mechanisms'.
- **It does not help a model that cannot find the repair.** Gemma 4 E2B:
  the check fires in 27 of 46 attempts, but only 8 end in a full repair;
  Harness − ablation −0.042 [−0.179, +0.087].
- **It does little for models whose failure is the turn limit.** Qwen3.5 4B
  +0.011 [−0.109, +0.141], Qwen3.5 9B +0.042 [−0.033, +0.118]: the check
  works when it fires (28 of 28 full repairs), but most failures run out of
  turns and never reach it.
- **Over the four models the mechanisms' effect is positive on three but not
  significant**: +0.042 [−0.019, +0.102].
- **Combining skills and retrieval is not reliably better than either
  alone.** Without the mechanisms the combined agent ranges from +0.078
  (Gemma 4 E2B) to −0.103 [−0.197, −0.022] (Qwen3.5 9B) against RAG; this
  comparison also spans a larger context window and another run.
- **Fine-tuning and the Harness do not combine.** The fine-tuned Gemma
  adapters score lower in the Harness than with the prompt agent (Gemma 4
  E2B −0.222 [−0.375, −0.063]): fine-tuning already removed the early stops
  the Harness answers, and the adapters run into the turn limit instead.

The result matches the expectation written before the runs: a gain on the
Gemma models through the check before finishing, little on Qwen3.5; it holds
on Gemma 4 E4B and not on Gemma 4 E2B. The Harness can correct a model's
behaviour, not its missing knowledge.

## Question

1. Do the six mechanisms help: does the Harness score higher than its
   ablation on each model and over the four models?
2. How does the Harness compare with the skill and RAG agents of the
   development suite, run earlier with a smaller context window?
3. How often does each mechanism fire, and what does the model do next?
4. Which share of the gain falls on scenarios graded by readiness, which the
   check before finishing (A) also looks at?
5. What does the Harness cost in turns, tokens, peak context and time?

## Method

- **Conditions.** Harness: the frozen skill prompt plus the RAG search
  paragraph and one order sentence (D-068), `search_docs`, and the mechanisms
  A to F with the limits of D-067 and D-070. Ablation: the same agent with all
  six mechanisms off (D-071) through a configuration overlay, so the prompt
  and retrieval match.
- **Reference.** The skill and RAG agents of the
  [Kaggle development suite](../kaggle-development-suite/README.md), one
  attempt per scenario, not rerun. They ran with half the context window
  (32,768 tokens) and on other GPUs, so Harness − skill and Harness − RAG also
  compare windows and runs; only Harness − ablation compares the mechanisms alone.

  | Model       | Skill (full) | RAG (full) |
  | ----------- | -----------: | ---------: |
  | Gemma 4 E2B |   0.415 (17) | 0.429 (17) |
  | Gemma 4 E4B |   0.694 (29) | 0.679 (30) |
  | Qwen3.5 4B  |   0.840 (37) | 0.822 (37) |
  | Qwen3.5 9B  |   0.952 (42) | 0.971 (43) |

  Macro score over the 46 development scenarios, full successes in brackets.

- **Runs.** Four models, 46 development scenarios, 1 attempt per scenario and
  condition: 368 attempts for Harness and ablation. Limits D-039 (50 turns,
  100 tool calls, 60 s per tool call, 1,800 s per attempt), a context window of
  65,536 tokens (D-064). Attempts that end with `context deadline exceeded` count as
  failures with score 0 (researcher, 2026-12-04).
- **No tuning.** Mechanisms are not tuned on this run. A defect (a mechanism
  that does not behave as specified: wrong trigger, wrong text, crash,
  miscount) is fixed and the affected runs are repeated. A mechanism that works
  as specified but does not help stays (#35, approved 2026-11-16).
- **Context.** If an attempt reaches 48K tokens (75% of the window), context
  shortening is revisited (D-069).
- **Fine-tuned adapters in the Harness.** D-053 left running the adapted
  models in the Harness to be decided after this evaluation. As a check, the
  D-063 adapters of Gemma 4 E2B and Gemma 4 E4B, the models where fine-tuning
  and the Harness addressed different failures, ran in the Harness on the 8
  validation scenarios, 3 attempts each (researcher, 2026-12-06). The adapters
  were trained on the other 38 development scenarios, so only these 8 are
  clean. Compared with the same adapters under the prompt agent (two runs of
  the [fine-tuning study](../fine-tuning/README.md), 48 attempts).
- **Measures.** Per model and as the mean over models: macro score, full
  success, false completions, turn-limit endings, failed writes, peak context
  and overflows, turns, tokens, time. Paired differences per scenario with a
  95% bootstrap interval over scenarios (D-049): Harness − skill, Harness −
  RAG, Harness − ablation, ablation − skill, ablation − RAG; "better of skill
  and RAG" is not used. Per mechanism: firings per attempt, recorded with turn
  and text, and the model's next action.

## Expected results

Written before the runs, from the earlier studies and the Harness smoke test
(two scenarios per model, full and ablation, 1 attempt each, 2026-12-04; #329).

- **The largest effect should come from A on the Gemma models.** Gemma reports
  an unverified repair in 65 of 108 attempts, and no prompt wording changed
  that ([stopping-rule study](../stopping-rule/README.md)). A responds to
  exactly this state; in the smoke test it fired 4 times in Gemma 4 E2B's two
  attempts and 2 times in Gemma 4 E4B's. Expected: fewer false completions and early stops, a
  gain concentrated on readiness-graded scenarios (question 4).
- **Little change on the Qwen3.5 models.** Their failure is the opposite: they
  keep working to the turn limit (Qwen3.5 4B: 25 of 54 attempts). Only the loop
  notice (F) addresses it, and F did not fire in the smoke test. Qwen3.5 9B is
  near its ceiling on many scenarios.
- **B and C should matter rarely but cleanly.** Failed writes are a minority of
  attempts; C turns a bad write into a dry-run error with the cluster
  unchanged. B did not fire in the smoke test.
- **The Harness costs turns and context.** `rollout_wait` and `inspect` (D, E)
  add tool calls, and A adds turns after a would-be final answer. Peak context
  near 48K would trigger the D-069 revisit.
- **Harness − ablation may stay inside the noise.** Single runs of one agent
  differ by up to 0.19 macro (#35), so only an effect of about 0.1 or more per
  model, or a consistent sign over the four models, can show.

## Results

### Outcomes

| Model       | Condition | Score | Full | Early stops | Turn limit | Turns |  Tokens | Peak context | Failed writes |
| ----------- | --------- | ----: | ---: | ----------: | ---------: | ----: | ------: | -----------: | ------------: |
| Gemma 4 E2B | Harness   | 0.466 |   19 |          27 |          0 |  14.6 | 109,406 |       19,394 |          1.24 |
| Gemma 4 E2B | ablation  | 0.507 |   21 |          25 |          0 |  11.3 |  74,398 |       16,048 |          1.13 |
| Gemma 4 E2B | skill     | 0.415 |   17 |          29 |          0 |  11.2 |  70,776 |       17,015 |          1.28 |
| Gemma 4 E2B | RAG       | 0.429 |   17 |          29 |          0 |   9.9 |  52,071 |       16,473 |          0.61 |
| Gemma 4 E4B | Harness   | 0.833 |   37 |           9 |          0 |  15.4 | 133,382 |       30,446 |          1.17 |
| Gemma 4 E4B | ablation  | 0.676 |   28 |          18 |          0 |  12.4 |  88,627 |       19,086 |          0.83 |
| Gemma 4 E4B | skill     | 0.694 |   29 |          17 |          0 |  12.8 |  91,095 |       20,034 |          1.04 |
| Gemma 4 E4B | RAG       | 0.679 |   30 |          16 |          0 |  11.7 |  55,600 |       16,036 |          1.00 |
| Qwen3.5 4B  | Harness   | 0.835 |   37 |           0 |         22 |  42.7 | 598,019 |       33,286 |          0.96 |
| Qwen3.5 4B  | ablation  | 0.824 |   37 |           1 |         19 |  40.5 | 555,896 |       33,453 |          1.50 |
| Qwen3.5 4B  | skill     | 0.840 |   37 |           2 |         19 |  40.3 | 527,864 |       32,709 |          1.39 |
| Qwen3.5 4B  | RAG       | 0.822 |   37 |           1 |         19 |  38.5 | 463,187 |       31,025 |          1.02 |
| Qwen3.5 9B  | Harness   | 0.909 |   41 |           2 |         13 |  36.1 | 459,052 |       35,389 |          0.57 |
| Qwen3.5 9B  | ablation  | 0.868 |   38 |           5 |          8 |  28.9 | 376,242 |       33,664 |          0.85 |
| Qwen3.5 9B  | skill     | 0.952 |   42 |           3 |          5 |  28.0 | 324,253 |       28,234 |          0.50 |
| Qwen3.5 9B  | RAG       | 0.971 |   43 |           3 |          4 |  26.7 | 252,226 |       28,570 |          0.78 |

Score is the macro score over the 46 scenarios; the other columns count
attempts, except turns, tokens and failed writes (mean per attempt) and peak
context (largest). No attempt timed out or reached 48K tokens, so the
context-shortening revisit of D-069 is not triggered.

### Paired differences

| Model            | Harness − ablation      | Harness − skill         | Harness − RAG           | ablation − skill        | ablation − RAG          |
| ---------------- | ----------------------- | ----------------------- | ----------------------- | ----------------------- | ----------------------- |
| Gemma 4 E2B      | −0.042 [−0.179, +0.087] | +0.051 [−0.091, +0.188] | +0.036 [−0.089, +0.159] | +0.092 [−0.051, +0.234] | +0.078 [−0.054, +0.219] |
| Gemma 4 E4B      | +0.158 [+0.027, +0.295] | +0.139 [−0.007, +0.290] | +0.154 [+0.000, +0.307] | −0.018 [−0.134, +0.100] | −0.003 [−0.154, +0.144] |
| Qwen3.5 4B       | +0.011 [−0.109, +0.141] | −0.005 [−0.143, +0.132] | +0.012 [−0.107, +0.130] | −0.016 [−0.143, +0.109] | +0.001 [−0.142, +0.146] |
| Qwen3.5 9B       | +0.042 [−0.033, +0.118] | −0.043 [−0.105, +0.004] | −0.062 [−0.149, +0.014] | −0.084 [−0.167, −0.012] | −0.103 [−0.197, −0.022] |
| Mean over models | +0.042 [−0.019, +0.102] | +0.036 [−0.027, +0.099] | +0.035 [−0.026, +0.095] | −0.007 [−0.065, +0.051] | −0.007 [−0.072, +0.059] |

Mean of per-scenario score differences, 95% bootstrap interval over scenarios
(D-049); the mean over models resamples scenarios within each model.

- **Gemma 4 E4B** is the only model where the mechanisms help with an
  interval above zero, and the only one where the ablation matches the
  reference agents: the whole gap to skill and RAG is the mechanisms'.
- **Qwen3.5 9B** loses about 0.1 by combining the skill and retrieval in one
  agent; the mechanisms win back 0.04. Its attempts get longer in the
  combined agent (28.9 turns against 26.7 to 28.0) and longer again with the
  mechanisms (36.1), and more of them end at the turn limit (8, then 13,
  against 4 to 5).
- **Gemma 4 E2B** scores higher than the reference in both Harness and
  ablation, so that gap comes from the combined agent, not the mechanisms.

### What the mechanisms do

| Model       | A check | B patch | C dry-run | D rollout_wait | E inspect | F loop | Attempts with A | Full repair after A | Stopped again after A |
| ----------- | ------: | ------: | --------: | -------------: | --------: | -----: | --------------: | ------------------: | --------------------: |
| Gemma 4 E2B |    1.11 |    0.07 |      0.98 |           0.70 |      1.65 |   0.00 |              27 |                   8 |                    19 |
| Gemma 4 E4B |    0.85 |    0.02 |      0.98 |           0.74 |      1.02 |   0.00 |              20 |                  15 |                     5 |
| Qwen3.5 4B  |    0.46 |    0.00 |      0.28 |           0.22 |      0.48 |   0.02 |              12 |                  12 |                     0 |
| Qwen3.5 9B  |    0.61 |    0.00 |      0.22 |           0.15 |      1.37 |   0.00 |              16 |                  16 |                     0 |

Firings per attempt; A to F as in
[benchmark.md](../../benchmark.md#harness-specification). No mechanism fired
in any ablation attempt.

- **A, the check before finishing, carries the effect.** It turns a would-be
  final answer into more work: on Gemma 4 E4B into a full repair in 15 of 20
  attempts, on Gemma 4 E2B in 8 of 27 (the model stops again in 19), on the
  Qwen3.5 models in every case.
- **C, the server-side dry-run, fires about once per Gemma attempt** and
  lowers failed writes on the Qwen3.5 models (4B 1.50 → 0.96, 9B 0.85 →
  0.57); it does not move the score.
- **B and F almost never fire** (at most 0.07 per attempt): patch syntax
  errors and repeated commands are rare in these runs.

### Readiness and other criteria

| Model       | Harness, readiness | Ablation, readiness | Harness, other | Ablation, other |
| ----------- | -----------------: | ------------------: | -------------: | --------------: |
| Gemma 4 E2B |              0.500 |               0.594 |          0.470 |           0.485 |
| Gemma 4 E4B |              0.844 |               0.719 |          0.818 |           0.636 |
| Qwen3.5 4B  |              0.875 |               0.812 |          0.818 |           0.818 |
| Qwen3.5 9B  |              0.938 |               0.906 |          0.894 |           0.864 |

Share of passed grading criteria whose identifier names readiness, and of the
others. On Gemma 4 E4B the gain falls on both (readiness 0.719 → 0.844, other
0.636 → 0.818): continuing after the check completes the whole repair, not
only the rollout.

### Cost

The Harness adds turns and tokens on every model: 2 to 7 turns and 35,000 to 83,000 tokens per attempt over the ablation, and 14 to 89% more time per attempt (same hardware). Peak context stays below 36K.

### Fine-tuned adapters in the Harness

| Model       | Weights    | Agent   | Attempts | Score | Full | Early stops | Turn limit |
| ----------- | ---------- | ------- | -------: | ----: | ---: | ----------: | ---------: |
| Gemma 4 E2B | base       | prompt  |       48 | 0.233 |    9 |          39 |          0 |
| Gemma 4 E2B | fine-tuned | prompt  |       48 | 0.479 |   21 |           4 |         27 |
| Gemma 4 E2B | base       | Harness |        8 | 0.354 |    2 |           6 |          0 |
| Gemma 4 E2B | fine-tuned | Harness |       24 | 0.257 |    5 |           2 |         18 |
| Gemma 4 E4B | base       | prompt  |       48 | 0.639 |   29 |          19 |          0 |
| Gemma 4 E4B | fine-tuned | prompt  |       48 | 0.750 |   35 |           2 |         14 |
| Gemma 4 E4B | base       | Harness |        8 | 0.875 |    7 |           1 |          0 |
| Gemma 4 E4B | fine-tuned | Harness |       24 | 0.674 |   15 |           1 |          8 |

The 8 validation scenarios; the prompt-agent rows are the fine-tuning study's
runs with the same context window. Fine-tuned + Harness − fine-tuned + prompt:
Gemma 4 E2B −0.222 [−0.375, −0.063], Gemma 4 E4B −0.076 [−0.194, +0.056].

- **Both methods remove the same failure.** Fine-tuning and the Harness each
  cut Gemma's early stops (E4B: 19 of 48 with the base model and the prompt
  agent, 2 of 48 fine-tuned, 1 of 8 in the Harness), so the combination has nothing left
  to add there.
- **The adapters do not use the Harness's tools well.** They were trained on
  the prompt agent's tools; in the Harness the fine-tuned Gemma 4 E2B calls
  `inspect` 3.9 times per attempt (1.7 for the base model) and ends 18 of 24
  attempts at the turn limit.

## Conclusions

- **The Harness is frozen as specified** (pending approval): no mechanism
  showed a defect, and a mechanism that works but does not help stays (#35).
- **A runtime check fixes a behaviour failure that prompts and training data
  did not.** Gemma's premature final answers resisted every prompt wording
  ([stopping-rule study](../stopping-rule/README.md)), and changing the
  training trajectories only moved them
  ([stopping-variant validation](../stopping-variant-validation/README.md)).
  Showing the model the cluster's state at the moment it stops does fix them,
  when the model has the knowledge to act on it.
- **The Harness's effect depends on the model's failure, not its size.** It
  helps the model that stops too early, not the weaker model that cannot find
  the repair nor the models that run out of turns. The final experiment should
  expect a Harness gain on Gemma 4 E4B and little elsewhere.
- **Fine-tuned models stay with the prompt agent in the final experiment**
  (D-053 left this open): in the Harness they score lower, on both models
  tested. Recording this waits for the researcher's approval.

## Limitations

- 1 attempt per scenario: single runs of one agent differ by up to 0.19 macro.
  The one significant effect, Gemma 4 E4B, rests on one run per condition.
- The skill and RAG reference ran with half the context window and on other
  GPUs. Harness − skill and Harness − RAG are reported as a comparison with
  the development suite, not as the effect of the Harness alone; Harness −
  ablation is.
- A overlaps with readiness criteria; limit criteria (least privilege, taints
  left intact, configuration values) get no signal from A.
- The mechanisms were specified from the development scenarios; their effect
  on the held-out set is measured only in the final experiment.
- The fine-tuned check covers 8 scenarios and two models; the base model in
  the Harness has only one attempt per scenario there.

## Evidence

[`results.py`](results.py) computes every table from the raw runs in
[`raw/benchmark/`](raw/benchmark/) and the development suite's skill and RAG
runs.

| Run                            | Model       | Condition                   | Attempts |
| ------------------------------ | ----------- | --------------------------- | -------: |
| `run-2026-12-05-22-44-27-429Z` | Gemma 4 E2B | Harness                     |       46 |
| `run-2026-12-05-23-12-48-284Z` | Gemma 4 E2B | ablation                    |       46 |
| `run-2026-12-05-22-48-06-971Z` | Gemma 4 E4B | Harness                     |       46 |
| `run-2026-12-05-23-32-58-333Z` | Gemma 4 E4B | ablation                    |       46 |
| `run-2026-12-05-22-35-07-294Z` | Qwen3.5 4B  | Harness                     |       46 |
| `run-2026-12-06-00-02-39-626Z` | Qwen3.5 4B  | ablation                    |       46 |
| `run-2026-12-05-23-33-36-665Z` | Qwen3.5 9B  | Harness                     |       46 |
| `run-2026-12-06-00-44-02-022Z` | Qwen3.5 9B  | ablation                    |       46 |
| `run-2026-12-06-00-16-01-374Z` | Gemma 4 E2B | fine-tuned + Harness, 8 × 3 |       24 |
| `run-2026-12-06-00-15-05-563Z` | Gemma 4 E4B | fine-tuned + Harness, 8 × 3 |       24 |
