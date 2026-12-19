# Fine-tuning the four models

## Summary

This study trains the LoRA adapters of the fine-tuned condition (D-053) on the
trajectories of two teachers, Qwen3.5 9B and DeepSeek V4.1 Flash (D-054), and
measures what they change on scenarios the adapters never saw. It feeds the
choice of teacher for the final experiment (D-060): the Qwen3.5 9B teacher was
chosen (D-063).

- **The Qwen3.5 9B teacher's adapters help the Gemma students, not the Qwen
  students.** On the unseen validation scenarios they score +0.247 above the
  base on Gemma 4 E2B (95% interval +0.010 to +0.469) and +0.111 on Gemma 4
  E4B, but only +0.010 and +0.014 on Qwen3.5 4B and 9B. Pooled over the four
  models the gain is +0.095 (−0.033 to +0.207), not clearly above zero.
- **The DeepSeek V4.1 Flash teacher's adapters gain nothing** (pooled −0.003,
  −0.067 to +0.066). On Gemma 4 E2B they score 0.299 below the Qwen teacher's
  (−0.514 to −0.076); on the other models the two teachers cannot be told
  apart.
- **What the adapters change most is when the agent stops.** Gemma 4 E2B's
  base ends 39 of 48 attempts early, without a full repair, after 11 turns; its
  Qwen-teacher adapter does so in 4 of 48 and works 42 turns.
- **Each teacher passes on its own style, and the DeepSeek style does not suit
  small models.** The DeepSeek teacher's adapters write 2 to 3 times as many
  tokens per turn as the Qwen teacher's. Gemma 4 E2B then stops early with a
  report that claims success (41 of 48 attempts end without a full repair); the
  stronger models run into the 1,800-second limit instead (up to 13 of 48).
- **A single run of 3 attempts per scenario cannot resolve these effects.**
  Two runs of the same condition differ by 0.11 on average (root mean square)
  and by up to 0.26, as much as every adapter effect measured. Each condition
  was therefore run twice; Qwen3.5 4B's single-run gain of +0.174 became
  +0.010.
- **Three epochs over-train by the held-out loss** (lowest after epoch 1 for
  the Qwen teacher's adapters, epoch 2 for the DeepSeek teacher's), and the
  loss does not predict the agent's score. Training cost $25.19 on Modal.
- **A second set of adapters trains on the stopping variants** of the Qwen
  teacher's data (truncated and continued trajectories) for $10.77; their
  validation is pending.

## Question

1. Does an adapter trained on Qwen3.5 9B trajectories or one trained on
   DeepSeek V4.1 Flash trajectories make each of the four models a better agent
   on the validation scenarios?
2. Does an adapter change the measured stopping failures (Gemma stops before
   the repair is verified, Qwen keeps checking after it is done)?
3. Do 3 epochs over-train: does the held-out loss rise in the later epochs?
4. What does training cost, in A100 hours?

## Method

**Data.** The frozen whole-trajectory datasets of the two teachers
([training datasets](../training-dataset/README.md)) on the 38 training
scenarios: 153 Qwen3.5 9B examples (37 scenarios; the teacher has none on
`readonly-rootfs`) and 181 DeepSeek V4.1 Flash examples (38 scenarios), about
1.2M and 1.5M tokens per student, all under the 16,384-token cap. DeepSeek
turns without reasoning and attempts whose only issue is a forceful write are
kept (D-061).

**Adapters.** Each of Gemma 4 E2B, Gemma 4 E4B, Qwen3.5 4B and Qwen3.5 9B on
each teacher's dataset (D-060), with one training setup (D-059), described by
`finetune/manifests/lora-<teacher>-data.yaml`:

| Value                | Setting                                                        |
| -------------------- | -------------------------------------------------------------- |
| LoRA rank / alpha    | 16 / 16, dropout 0                                             |
| Adapted projections  | attention, MLP, Qwen3.5's Gated DeltaNet inputs                |
| Epochs               | 3, one trajectory per step (459 steps Qwen data, 543 DeepSeek) |
| Optimizer            | AdamW, learning rate 1e-4, weight decay 0.01, clipping at 1.0  |
| Schedule             | linear warm-up over 5% of the steps, cosine decay to 0         |
| Precision, seed, GPU | bfloat16, seed 0, one Modal A100 40 GB                         |

The values follow
[Google's Gemma 4 LoRA guide](https://ai.google.dev/gemma/docs/core/huggingface_text_finetune_qlora),
[Unsloth's Qwen3.5 guide](https://unsloth.ai/docs/models/qwen3.5/fine-tune) and
[Unsloth's LoRA hyperparameter guide](https://unsloth.ai/docs/get-started/fine-tuning-llms-guide/lora-hyperparameters-guide)
(checked 2026-11-25), with a lower learning rate because each step is one
trajectory instead of a batch of 16. The adapters after epoch 3 are kept and
served by llama.cpp next to the unchanged base model (D-062).

**Validation (question 1 and 2).** Each adapter and each base model runs the
frozen prompt agent on the 8 validation scenarios, which no teacher trajectory
covers. A run is 3 attempts per scenario; every condition was run twice, and
the results pool both runs (48 attempts per condition). Limits
are the benchmark's: 50 turns and 1,800 seconds per attempt, with a
65,536-token context window (D-064). The score of an attempt is the weighted share of
its passed checks; a model's macro score is the mean over scenarios of the
scenario's mean score, from 0 to 1. Differences come with a 95% paired
bootstrap interval over the 8 scenarios from the benchmark's `analyze`
(D-049); the pooled difference averages the four models' differences in each
scenario and resamples the scenarios. "Stopped
early" counts attempts the agent ended with its own report and less than full
marks.

**Trained-on scenarios.** Each adapter and base ran the prompt agent once on
all 46 development scenarios, 38 of which the adapters were trained on
(32,768-token window). This sweep was added after the validation runs.

**Held-out loss (question 3).** Mean cross-entropy over the assistant tokens
of 16 full-score DeepSeek V4.1 Flash attempts on the validation scenarios (the
ones that fit the 16,384-token cap; `hostpath-fsgroup` drops out), before
training and after each epoch. It shows over-training; it selects nothing.

## Results

The tables per model, with every scenario, each run and the trained-on sweep,
are in [Gemma 4 E2B](gemma-4-e2b.md), [Gemma 4 E4B](gemma-4-e4b.md),
[Qwen3.5 4B](qwen35-4b.md) and [Qwen3.5 9B](qwen35-9b.md).

### Unseen scenarios (question 1)

| Model       | Base          | Qwen3.5 9B teacher's adapter | DeepSeek teacher's adapter |
| ----------- | ------------- | ---------------------------- | -------------------------- |
| Gemma 4 E2B | 0.233 (9/48)  | 0.479 (21/48)                | 0.181 (6/48)               |
| Gemma 4 E4B | 0.639 (29/48) | 0.750 (35/48)                | 0.684 (30/48)              |
| Qwen3.5 4B  | 0.653 (29/48) | 0.663 (29/48)                | 0.691 (32/48)              |
| Qwen3.5 9B  | 0.865 (41/48) | 0.878 (41/48)                | 0.823 (38/48)              |

Macro score, with full repairs out of attempts in brackets.

| Model                   | Qwen teacher minus base   | DeepSeek teacher minus base | DeepSeek minus Qwen teacher |
| ----------------------- | ------------------------- | --------------------------- | --------------------------- |
| Gemma 4 E2B             | +0.247 (+0.010 to +0.469) | −0.052 (−0.146 to +0.035)   | −0.299 (−0.514 to −0.076)   |
| Gemma 4 E4B             | +0.111 (−0.118 to +0.333) | +0.045 (−0.083 to +0.167)   | −0.066 (−0.222 to +0.122)   |
| Qwen3.5 4B              | +0.010 (−0.125 to +0.149) | +0.038 (−0.104 to +0.184)   | +0.028 (−0.201 to +0.250)   |
| Qwen3.5 9B              | +0.014 (−0.160 to +0.201) | −0.042 (−0.188 to +0.104)   | −0.056 (−0.181 to +0.083)   |
| All four models, pooled | +0.095 (−0.033 to +0.207) | −0.003 (−0.067 to +0.066)   | −0.098 (−0.196 to +0.024)   |

- **The Qwen teacher's gain shrinks as the base gets stronger**: +0.247,
  +0.111, +0.010 and +0.014 for bases at 0.233, 0.639, 0.653 and 0.865.
- **The DeepSeek teacher's adapters help no model clearly** and fall behind
  the Qwen teacher's on Gemma 4 E2B, the only model where the teachers differ
  beyond the noise.
- **On Gemma 4 E2B the gain comes from four scenarios** that the base mostly
  fails (`antiaffinity-unschedulable` 0.00 → 0.67, `configmap-missing-key`
  0.42 → 1.00, `missing-rbac-binding` 0.11 → 0.56, `dns-name-resolution`
  0.00 → 0.50).

### How the adapters change the agent (question 2)

| Model       | Arm              | Mean turns | Turn limit | Stopped early | Timed out | Tokens per turn |
| ----------- | ---------------- | ---------: | ---------: | ------------: | --------: | --------------: |
| Gemma 4 E2B | base             |       11.1 |       0/48 |         39/48 |      0/48 |             349 |
| Gemma 4 E2B | Qwen teacher     |       41.6 |      27/48 |          4/48 |      0/48 |             168 |
| Gemma 4 E2B | DeepSeek teacher |       19.2 |       0/48 |         41/48 |      1/48 |             421 |
| Gemma 4 E4B | base             |       12.1 |       0/48 |         19/48 |      0/48 |             286 |
| Gemma 4 E4B | Qwen teacher     |       34.7 |      14/48 |          2/48 |      0/48 |             190 |
| Gemma 4 E4B | DeepSeek teacher |       20.5 |       2/48 |          9/48 |      7/48 |             470 |
| Qwen3.5 4B  | base             |       42.6 |      26/48 |          3/48 |      0/48 |             180 |
| Qwen3.5 4B  | Qwen teacher     |       35.5 |      18/48 |          4/48 |      0/48 |             241 |
| Qwen3.5 4B  | DeepSeek teacher |       25.6 |       3/48 |          3/48 |     13/48 |             584 |
| Qwen3.5 9B  | base             |       32.9 |       9/48 |          1/48 |      0/48 |             195 |
| Qwen3.5 9B  | Qwen teacher     |       30.2 |       6/48 |          3/48 |      0/48 |             217 |
| Qwen3.5 9B  | DeepSeek teacher |       20.6 |       1/48 |          5/48 |      5/48 |             441 |

Validation attempts, counted by how they ended. "Stopped early" is the agent's
own final report with less than full marks; tokens per turn is generated tokens
over turns.

- **The bases split by family.** The Gemma bases stop early after 11 to 12
  turns, with a peak context of about 7,200 tokens; most of their failures are
  early stops. The Qwen3.5 bases keep working, often to the turn limit.
- **The Qwen teacher's adapters teach persistence in short steps.** They write
  168 to 241 tokens per turn over 30 to 42 turns and almost never stop early
  (2 to 4 of 48). Their failures are turn-limit endings. On Gemma this is the
  change that raises the score; on the Qwen models, which already persist,
  little changes.
- **The DeepSeek teacher's adapters write long turns and take fewer of them**
  (421 to 584 tokens per turn over 19 to 26 turns). Gemma 4 E2B then stops
  early in 41 of 48 attempts, often claiming success it never checked: in one
  `container-crash-loop` attempt its last check shows the pod `0/1 Completed`
  with 4 restarts, and it reports "The application was unhealthy and has been
  restored." It learned the form of the teacher's final report, not the
  checking before it. The stronger students time out instead (25 of 144).
- **This fits what is known about distilling into small models**: students of
  3B parameters or fewer learn better from shorter chains and smaller teachers
  ([Li et al., 2025](https://arxiv.org/abs/2502.12143)), and a large size gap
  to the teacher hurts the student
  ([Mirzadeh et al., 2020](https://arxiv.org/abs/1902.03393)). Both study other
  tasks, and the teachers here differ in style as well as size, so the cause
  is not isolated.
- **Long turns also draft worse**: the share of accepted multi-token-prediction
  drafts falls by 0.12 to 0.22 with the DeepSeek teacher's adapters, against
  0.004 to 0.029 with the Qwen teacher's.

### Trained-on scenarios

One attempt on each of the 38 trained-on scenarios, adapter minus base, 95%
interval:

| Model                   | Qwen3.5 9B teacher        | DeepSeek teacher          |
| ----------------------- | ------------------------- | ------------------------- |
| Gemma 4 E2B             | +0.305 (+0.136 to +0.474) | +0.059 (−0.114 to +0.230) |
| Gemma 4 E4B             | +0.204 (+0.033 to +0.377) | +0.154 (−0.044 to +0.349) |
| Qwen3.5 4B              | +0.003 (−0.130 to +0.136) | −0.085 (−0.245 to +0.075) |
| Qwen3.5 9B              | −0.021 (−0.092 to +0.037) | −0.100 (−0.211 to −0.008) |
| All four models, pooled | +0.123 (+0.043 to +0.200) | +0.007 (−0.095 to +0.107) |

- **The Qwen teacher's Gemma adapters learn the training scenarios, and most
  of it carries over**: +0.305 and +0.204 here, the only per-model gains
  clearly above zero, against +0.247 and +0.111 on unseen scenarios. The Qwen
  bases have little room (0.848 and 0.982).
- **The DeepSeek teacher's adapters gain less even where both teachers
  trained** (−0.122 against the Qwen teacher's, −0.234 to −0.015). The stopping
  pattern holds here too: Gemma 4 E2B stops early in 26 of 38 (base), 1 (Qwen
  teacher) and 21 (DeepSeek teacher).

### How reliable one run is

Every validation condition ran twice, 3 attempts per scenario each, with the
same model, adapter, sampling, limits and server:

| Model       | Arm              | First run | Second run | Second minus first        |
| ----------- | ---------------- | --------: | ---------: | ------------------------- |
| Gemma 4 E2B | base             |     0.229 |      0.236 | +0.007 (−0.125 to +0.139) |
| Gemma 4 E2B | Qwen teacher     |     0.611 |      0.347 | −0.264 (−0.472 to −0.083) |
| Gemma 4 E2B | DeepSeek teacher |     0.194 |      0.167 | −0.028 (−0.236 to +0.125) |
| Gemma 4 E4B | base             |     0.667 |      0.611 | −0.056 (−0.333 to +0.236) |
| Gemma 4 E4B | Qwen teacher     |     0.722 |      0.778 | +0.056 (−0.056 to +0.167) |
| Gemma 4 E4B | DeepSeek teacher |     0.701 |      0.667 | −0.035 (−0.174 to +0.111) |
| Qwen3.5 4B  | base             |     0.583 |      0.722 | +0.139 (−0.167 to +0.431) |
| Qwen3.5 4B  | Qwen teacher     |     0.576 |      0.750 | +0.174 (+0.021 to +0.396) |
| Qwen3.5 4B  | DeepSeek teacher |     0.708 |      0.674 | −0.035 (−0.181 to +0.104) |
| Qwen3.5 9B  | base             |     0.875 |      0.854 | −0.021 (−0.062 to +0.000) |
| Qwen3.5 9B  | Qwen teacher     |     0.896 |      0.861 | −0.035 (−0.194 to +0.125) |
| Qwen3.5 9B  | DeepSeek teacher |     0.889 |      0.757 | −0.132 (−0.410 to +0.083) |

- **Two runs of one condition differ by 0.111 on average** (root mean square)
  and by up to 0.264. A difference of 0.1 to 0.2 between two single runs is
  within this range, and the scenario bootstrap does not fully capture it: 2 of
  these 12 intervals exclude zero and 1 touches it, where about 1 in 20 would
  be expected.
- **The same scenario flips between runs**: the Gemma 4 E4B and Qwen3.5 4B
  bases move by a third or more on 6 of 8 scenarios.

### Held-out loss (question 3)

| Model       | Base model | Qwen teacher, epochs 1 / 2 / 3 | DeepSeek teacher, epochs 1 / 2 / 3 |
| ----------- | ---------: | ------------------------------ | ---------------------------------- |
| Gemma 4 E2B |      1.831 | 1.472 / 1.499 / 1.551          | 1.012 / 0.952 / 0.956              |
| Gemma 4 E4B |      1.663 | 1.376 / 1.405 / 1.466          | 0.904 / 0.857 / 0.869              |
| Qwen3.5 4B  |      1.098 | 1.096 / 1.127 / 1.150          | 0.776 / 0.749 / 0.759              |
| Qwen3.5 9B  |      1.022 | 1.060 / 1.088 / 1.113          | 0.731 / 0.711 / 0.722              |

Mean cross-entropy on DeepSeek's own validation solutions; lower is better.

- **Three epochs over-train.** The loss is lowest after epoch 1 for every Qwen
  teacher's adapter and after epoch 2 for every DeepSeek teacher's adapter,
  and rises afterwards.
- **The loss does not predict the agent.** The DeepSeek teacher's adapters
  model DeepSeek's solutions far better (0.72 to 0.96 against 1.11 to 1.55) and
  score no better on the scenarios; the Qwen teacher's Qwen adapters end above
  their bases' loss and still score at or above their bases.

### Cost (question 4)

| Teacher             | Billed | Kept adapters, about | Training time of the kept adapters               |
| ------------------- | -----: | -------------------: | ------------------------------------------------ |
| Qwen3.5 9B          | $10.21 |               $10.21 | 35, 47, 89, 95 min (Gemma E2B, E4B, Qwen 4B, 9B) |
| DeepSeek V4.1 Flash | $14.98 |                $6.20 | 46, 60, 22, 32 min                               |

Modal A100 40 GB at $2.10 per GPU hour plus CPU and memory, about $2.26 per
hour in total. The estimate before training was about $14 for all eight.

- **The Qwen3.5 students trained 4 to 5 times slower on Python 3.15** (762
  and 721 against 4,024 and 2,712 tokens/s on Python 3.14), where
  `flash-linear-attention` does not import. The DeepSeek teacher's bill
  includes about $8.80 of runs that found this.

### Truncated and continued trajectories

The two stopping variants of the Qwen3.5 9B teacher's dataset
([training datasets](../training-dataset/README.md); D-056,
D-057) train a second set of adapters for all four models, with the same setup
(D-059). They test a second way to fine-tune, not the teacher.

- **Truncated** (`finetune/manifests/lora-qwen35-9b-truncated.yaml`): each kept
  trajectory cut after its first successful check that follows the last
  write, ending with its own final report, used instead of the whole
  trajectories. Aimed at checking on after the repair is done, which the Qwen
  bases do and the Gemma adapters above now do too (27 of 48 Gemma 4 E2B
  attempts end at the turn limit).
- **Continued** (`finetune/manifests/lora-qwen35-9b-continued.yaml`): the whole
  trajectories together with the teacher's continuations of Gemma attempts
  that stopped below full score, the loss masked on the inherited prefix.
  Aimed at stopping while the repair is unverified.

| Model       | Truncated: examples, epochs 1 / 2 / 3 | Continued: examples, epochs 1 / 2 / 3 | Whole trajectories, epochs 1 / 2 / 3 |
| ----------- | ------------------------------------- | ------------------------------------- | ------------------------------------ |
| Gemma 4 E2B | 147, 1.472 / 1.497 / 1.552            | 188, 1.438 / 1.469 / 1.501            | 1.472 / 1.499 / 1.551                |
| Gemma 4 E4B | 147, 1.373 / 1.415 / 1.474            | 188, 1.354 / 1.386 / 1.426            | 1.376 / 1.405 / 1.466                |
| Qwen3.5 4B  | 146, 1.092 / 1.123 / 1.148            | 187, 1.100 / 1.131 / 1.156            | 1.096 / 1.127 / 1.150                |
| Qwen3.5 9B  | 146, 1.037 / 1.073 / 1.098            | 187, 1.071 / 1.111 / 1.141            | 1.060 / 1.088 / 1.113                |

Held-out loss as in the table above; the whole trajectories have 153
examples.

- **The loss cannot show what the variants change.** It scores whole
  validation solutions, while truncation only removes the turns after the
  first verified check; the truncated Gemma adapters' loss equals the whole ones'.
  The continued adapters model the solutions slightly better on Gemma and
  slightly worse on Qwen3.5, and every variant is again lowest after epoch 1.
- **Their effect on the agent** is measured in the
  [stopping-variant validation](../stopping-variant-validation/README.md): no
  variant replaces its whole-trajectory adapter.
- **Cost $10.77** ($4.01 truncated, $6.76 continued) on Python 3.14, 12 to 31
  minutes per truncated and 21 to 61 minutes per continued adapter.

## Conclusions

- The final experiment uses the Qwen3.5 9B teacher's adapters (D-063,
  [decision log](../../decision-log.md)); the DeepSeek teacher's gain nothing.
- Fine-tuning on these datasets teaches working habits more than knowledge.
  A teacher that works in short, checked steps produces students that persist;
  one that reasons at length per turn produces students that stop unchecked or
  run out of time. The teacher's style matters more than its loss on solutions.
- Expect a gain where the base gives up early (Gemma) and little where it
  already persists (Qwen3.5).
- Comparing models on 8 scenarios needs at least 2 runs of 3 attempts per
  condition, or more scenarios.
- One or two epochs would fit the held-out loss better; whether they also give
  a better agent was not tested.
- Not done: truncated and continued variants of the DeepSeek teacher's
  dataset. Its Gemma 4 E2B adapter stops early and unchecked in 41 of 48
  attempts, which the continued variant targets; worth trying only if the
  Qwen teacher's continued adapters improve stopping.

## Limitations

- 8 validation scenarios: one scenario moves a macro score by 0.125, and on unseen
  scenarios no adapter's gain over its base clears its interval.
- The trained-on sweep has one attempt per scenario and ran with a
  32,768-token window.
- The two teachers' Qwen3.5 4B and 9B adapters were trained on different Python
  versions (3.15 without, 3.14 with the `flash-linear-attention` kernels),
  which compute the same layers with different rounding.
- "Stopped early" stands in for the stopping study's measure of final reports
  on an unverified repair, which is not computed here.
- The held-out loss uses one teacher's solutions, which favours the DeepSeek
  teacher's adapters.

## Earlier tries

- **Validation with a 32,768-token window.** The first run lost 19 of 96
  DeepSeek-teacher and 3 of 96 Qwen-teacher attempts to the full window, so it
  measured the window as well. At 65,536 tokens no attempt reached it (largest
  peak 58,773).
- **Validation from the trained-on sweep.** The sweep's single attempts on the
  8 validation scenarios differ from the 3-attempt runs by up to 0.57
  (Qwen3.5 4B: 0.292 against 0.861) and were not used to judge the adapters.
- **More kind clusters per runner.** With 3 or 4 per GitHub runner, the
  scenarios that need cluster Services failed setup; at most 2 with raised
  inotify limits
  ([kind's known issues](https://kind.sigs.k8s.io/docs/user/known-issues/#pod-errors-due-to-too-many-open-files))
  fixed it, and the failed setups were rerun.

## Evidence

[`results.py`](results.py) recomputes every benchmark table from the raw
attempts: `python3 results.py --context 65536` for the validation tables and
the run-to-run comparison, `python3 results.py --teacher <teacher>-data` for
the trained-on sweep and the 32,768-token runs, and `python3 results.py
--details` for the per-model files. The raw attempts, with each
Kaggle session's server statistics, are under [raw/benchmark/](raw/benchmark/);
the training runs' settings, logs and per-epoch losses are under
[raw/](raw/), one folder per Modal run.

The adapters are private Hugging Face repositories
(`adapter_model.safetensors`, `adapter-f16.gguf` and the training metrics):

| Repository                                        | Revision   |
| ------------------------------------------------- | ---------- |
| `Nasus20202/gemma-4-e2b-lora-qwen35-9b-data`      | `c8c9c31d` |
| `Nasus20202/gemma-4-e4b-lora-qwen35-9b-data`      | `b1a8f385` |
| `Nasus20202/qwen35-4b-lora-qwen35-9b-data`        | `45faaf76` |
| `Nasus20202/qwen35-9b-lora-qwen35-9b-data`        | `355b8890` |
| `Nasus20202/gemma-4-e2b-lora-deepseek-flash-data` | `9e27cd3c` |
| `Nasus20202/gemma-4-e4b-lora-deepseek-flash-data` | `c483cf29` |
| `Nasus20202/qwen35-4b-lora-deepseek-flash-data`   | `d6c288ee` |
| `Nasus20202/qwen35-9b-lora-deepseek-flash-data`   | `82b2fc86` |
| `Nasus20202/gemma-4-e2b-lora-qwen35-9b-truncated` | `adf56776` |
| `Nasus20202/gemma-4-e4b-lora-qwen35-9b-truncated` | `66be81ef` |
| `Nasus20202/qwen35-4b-lora-qwen35-9b-truncated`   | `ad5f3910` |
| `Nasus20202/qwen35-9b-lora-qwen35-9b-truncated`   | `310873a9` |
| `Nasus20202/gemma-4-e2b-lora-qwen35-9b-continued` | `f3a072ff` |
| `Nasus20202/gemma-4-e4b-lora-qwen35-9b-continued` | `7589ffc1` |
| `Nasus20202/qwen35-4b-lora-qwen35-9b-continued`   | `c784bccf` |
| `Nasus20202/qwen35-9b-lora-qwen35-9b-continued`   | `b9184faa` |
