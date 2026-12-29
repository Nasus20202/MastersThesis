# Control C: Doubled turn and tool-call cap (`turn-cap-100`)

In the [final evaluation](../final-evaluation/README.md), two model–condition pairs exhausted the 50-turn limit in more than half of all held-out attempts: Qwen3.5 4B (`prompt`, 62/120 = 51.7% at turn 50) and cross-family LoRA fine-tuned Gemma 4 E2B (`fine-tuning`, 72/120 = 60.0% at turn 50, plus 2 attempt timeouts). This control doubles the turn and tool-call budgets to distinguish productive slow investigation from unproductive looping.

## Experimental setup

Both models ran [configs/turn-cap-100.yaml](configs/turn-cap-100.yaml) with `max_turns: 100` (up from 50) and `max_tool_calls: 200` (up from 100), keeping the `prompt` agent, vendor sampling, 65,536-token context window, 60 s per-command timeout and 1,800 s attempt timeout unchanged.

## Summary and paired contrasts

| Model & Condition   | 50t Macro [95% CI]   | 100t Macro [95% CI]      | Paired Macro Δ (`100t − 50t`) | Full (`50t → 100t`) | Paired Full Δ (`100t − 50t`) | Consist. `5/5` (`50t → 100t`) | Solved >50t |
| ------------------- | -------------------- | ------------------------ | ----------------------------- | ------------------: | ---------------------------- | ----------------------------: | ----------: |
| Gemma 4 E2B (LoRA)  | 0.483 [0.369, 0.600] | **0.550 [0.444, 0.661]** | +0.067 [−0.017, +0.153]       |     34/120 → 47/120 | **+10.8 pp [+2.5, +20.0]**   |                         2 → 3 |          16 |
| Qwen3.5 4B (Prompt) | 0.767 [0.672, 0.853] | **0.869 [0.772, 0.947]** | **+0.103 [+0.047, +0.164]**   |     77/120 → 97/120 | **+16.7 pp [+8.3, +25.0]**   |                        8 → 15 |          35 |

Cross-condition paired comparisons against 50-turn held-out runs:

- **Qwen3.5 4B (`prompt`, 100t)** exceeds 50-turn `baseline` by **`+0.097 [+0.033, +0.161]`**, 50-turn `rag` by **`+0.081 [+0.014, +0.158]`**, and even edges above 50-turn `rag-check` (`0.828`) by `+0.042 [−0.036, +0.119]`. Giving Qwen3.5 4B more turns yields a larger gain than any 50-turn adaptation method tested.
- **Gemma 4 E2B (LoRA, 100t)** exceeds 50-turn base `prompt` by **`+0.092 [+0.014, +0.169]`** (resolving the `Fine-tuning − Prompt` contrast that was unresolved at `+0.025 [−0.078, +0.122]` under the 50-turn cap), and edges above 50-turn `rag` (`+0.053 [−0.022, +0.128]`) and 50-turn `harness` (`+0.026 [−0.054, +0.108]`), making it the highest-scoring Gemma 4 E2B configuration overall.

## Termination modes and compute cost

| Model & Condition   | Budget | Clean solved | Turn-limit solved | Early stop unsolved | Turn-limit unsolved | 1,800 s timeout | Mean turns (solved) | Mean tokens | Mean duration |
| ------------------- | -----: | -----------: | ----------------: | ------------------: | ------------------: | --------------: | ------------------: | ----------: | ------------: |
| Gemma 4 E2B (LoRA)  |    50t |           30 |                 4 |                  16 |                  68 |               2 |         41.5 (32.5) |        428K |         456 s |
| Gemma 4 E2B (LoRA)  |   100t |           45 |                 2 |                  22 |                  47 |               4 |         66.9 (42.4) |      1,179K |         611 s |
| Qwen3.5 4B (Prompt) |    50t |           50 |                27 |                   8 |                  35 |               0 |         40.3 (36.7) |        380K |         369 s |
| Qwen3.5 4B (Prompt) |   100t |           95 |                 2 |                   7 |                  14 |               2 |         50.4 (43.1) |        645K |         552 s |

## Mechanistic findings

1. **The 50-turn cap truncated real multi-step repairs, especially on Qwen3.5 4B.** Under the 50-turn budget, 27 of Qwen3.5 4B's 77 solved attempts were still running at turn 50 and another 35 failed at turn 50. Under 100 turns, clean completions jump from 50 to **95**, turn-limit failures drop from 35 to **14**, and **35 full repairs complete between turns 51 and 100**. Gains are broad across held-out fault classes—including `secret-double-encoded` (`0.33 → 0.87`, `+0.53`), `downward-api-env` (`0.67 → 1.00`, `+0.33`), `service-externalname` (`0.73 → 1.00`, `+0.27`), `serviceaccount-missing` (`0.73 → 1.00`, `+0.27`), `init-container-order` (`0.80 → 1.00`, `+0.20`) and `job-active-deadline` (`0.80 → 1.00`, `+0.20`).
2. **Cross-family LoRA fine-tuning traded turn efficiency for persistence.** Because Gemma 4 E2B was fine-tuned on Qwen3.5 9B trajectories (averaging ~30 turns per attempt), its mean episode length jumped from `10.1` turns (base `prompt`) to `41.5` turns at 50t and `66.9` turns at 100t. Lifting the cap lets LoRA E2B rescue 16 additional full repairs past turn 50 (e.g. `statefulset-partition-stale` `+0.47`, `deployment-paused-rollout` `+0.40`, `pvc-dynamic-mount` `+0.40`), pushing full-repair rate up by `+10.8 pp [+2.5, +20.0]`. However, 47/120 attempts still hit turn 100 without solving, inflating mean token consumption **2.76×** (`428K → 1,179K` per attempt, `141.5M` tokens in one run—nearly 29× the base `prompt` 50t run's `4.8M`).
3. **Wall-clock ceiling emerges near turn 100.** Six of the 240 attempts hit the 1,800 s attempt timeout after 63–99 genuine inference turns without infrastructure faults: four on Gemma 4 E2B LoRA (`cluster-scoped-read` turn 63, `image-pull-never` turn 83, `secret-file-volume` turn 84, `pv-released-claimref` turn 99) and two on Qwen3.5 4B (`secret-file-volume` turns 93 and 98). All six are scored as failed attempts in the tables above.

## Per-scenario macro scores (24 held-out scenarios)

| Scenario                        | E2B-FT 50t | E2B-FT 100t | Δ E2B-FT | Qwen 4B 50t | Qwen 4B 100t | Δ Qwen 4B |
| ------------------------------- | ---------: | ----------: | -------: | ----------: | -----------: | --------: |
| `admission-policy-label`        |       0.33 |        0.47 |    +0.13 |        0.87 |         1.00 |     +0.13 |
| `cluster-scoped-read`           |       0.33 |        0.33 |    +0.00 |        0.60 |         0.73 |     +0.13 |
| `deployment-paused-rollout`     |       0.60 |        1.00 |    +0.40 |        1.00 |         1.00 |     +0.00 |
| `downward-api-env`              |       0.60 |        0.87 |    +0.27 |        0.67 |         1.00 |     +0.33 |
| `emptydir-sizelimit-eviction`   |       0.60 |        0.53 |    -0.07 |        1.00 |         1.00 |     +0.00 |
| `hostnetwork-dns-policy`        |       0.33 |        0.60 |    +0.27 |        1.00 |         1.00 |     +0.00 |
| `hostport-conflict`             |       0.60 |        0.67 |    +0.07 |        1.00 |         1.00 |     +0.00 |
| `image-pull-never`              |       0.87 |        0.80 |    -0.07 |        1.00 |         1.00 |     +0.00 |
| `init-container-order`          |       0.20 |        0.33 |    +0.13 |        0.80 |         1.00 |     +0.20 |
| `job-active-deadline`           |       0.60 |        0.47 |    -0.13 |        0.80 |         1.00 |     +0.20 |
| `node-cordoned`                 |       0.27 |        0.13 |    -0.13 |        0.87 |         1.00 |     +0.13 |
| `pdb-min-available`             |       0.87 |        0.47 |    -0.40 |        0.80 |         0.87 |     +0.07 |
| `priorityclass-missing`         |       0.93 |        0.80 |    -0.13 |        1.00 |         1.00 |     +0.00 |
| `pv-released-claimref`          |       0.53 |        0.27 |    -0.27 |        0.73 |         0.87 |     +0.13 |
| `pvc-dynamic-mount`             |       0.00 |        0.40 |    +0.40 |        0.80 |         0.80 |     +0.00 |
| `resourcequota-create`          |       0.07 |        0.27 |    +0.20 |        0.40 |         0.33 |     -0.07 |
| `rolebinding-subject-namespace` |       0.47 |        0.73 |    +0.27 |        1.00 |         1.00 |     +0.00 |
| `seccomp-profile-missing`       |       0.40 |        0.47 |    +0.07 |        0.60 |         0.73 |     +0.13 |
| `secret-double-encoded`         |       0.13 |        0.13 |    +0.00 |        0.33 |         0.87 |     +0.53 |
| `secret-file-volume`            |       0.13 |        0.27 |    +0.13 |        0.33 |         0.20 |     -0.13 |
| `service-externalname`          |       0.33 |        0.33 |    +0.00 |        0.73 |         1.00 |     +0.27 |
| `service-selector-mismatch`     |       1.00 |        1.00 |    +0.00 |        1.00 |         1.00 |     +0.00 |
| `serviceaccount-missing`        |       1.00 |        1.00 |    +0.00 |        0.73 |         1.00 |     +0.27 |
| `statefulset-partition-stale`   |       0.40 |        0.87 |    +0.47 |        0.33 |         0.47 |     +0.13 |
