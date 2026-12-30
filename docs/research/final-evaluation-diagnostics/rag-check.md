# Control B: Skill-free Harness (`rag-check`)

In the [final evaluation](../final-evaluation/README.md), `harness` combined three components: Kubernetes 1.37 BM25 retrieval (`search_docs`), structured runbook skills (`list_skills` / `load_skill` plus a skill-catalogue system prompt), and the live cluster completion check (`check_before_finishing`). On held-out scenarios, `harness` scored `0.710`—trailing `rag` (`0.733`) while consuming 62% more tokens. This control ablates the skill layer to test whether skills dragged `harness` down or whether `check_before_finishing` itself hurt generalization.

## Experimental setup

All four held-out models ran [configs/rag-check.yaml](configs/rag-check.yaml), which invokes the `harness` agent with `agents.harness.skills: false` and `rag`'s concise system prompt. Because full `harness` inherits `skill`'s separate skill-oriented system prompt, `rag-check` is a combined ablation of the complete skill layer—removing both the skill tools (`list_skills` / `load_skill`) and the skill-oriented prompt framing while retaining `search_docs` and `check_before_finishing`.

## Summary across models

| Model            | Prompt | Skill |   RAG | Harness | **RAG+check** | `RAG+check − Harness`       | `RAG+check − RAG`       | `RAG+check − Prompt`        | Full (`Har → R+C`) | Consist. `5/5` (`Har → R+C`) |
| ---------------- | -----: | ----: | ----: | ------: | ------------: | --------------------------- | ----------------------- | --------------------------- | -----------------: | ---------------------------: |
| Gemma 4 E2B      |  0.458 | 0.453 | 0.497 |   0.524 |         0.481 | −0.043 [−0.115, +0.025]     | −0.017 [−0.094, +0.058] | +0.022 [−0.053, +0.097]     |      37.5% → 31.7% |                        2 → 1 |
| Gemma 4 E4B      |  0.650 | 0.589 | 0.728 |   0.678 |     **0.736** | **+0.058 [+0.017, +0.100]** | +0.008 [−0.089, +0.103] | **+0.086 [+0.006, +0.172]** |      56.7% → 63.3% |                        4 → 4 |
| Qwen3.5 4B       |  0.767 | 0.775 | 0.789 |   0.756 |     **0.828** | **+0.072 [+0.008, +0.144]** | +0.039 [−0.006, +0.086] | **+0.061 [+0.003, +0.122]** |      66.7% → 75.8% |                      10 → 11 |
| Qwen3.5 9B       |  0.939 | 0.906 | 0.917 |   0.883 |     **0.933** | **+0.050 [+0.017, +0.089]** | +0.017 [−0.006, +0.044] | −0.006 [−0.033, +0.022]     |      83.3% → 89.2% |                      16 → 20 |
| **4-Model Mean** |  0.703 | 0.681 | 0.733 |   0.710 |     **0.744** | **+0.034 [+0.001, +0.071]** | +0.012 [−0.018, +0.041] | **+0.041 [+0.015, +0.069]** |      61.0% → 65.0% |                      32 → 36 |

## Completion-check telemetry and token cost

| Model       | Mean turns (`RAG / Har / R+C`) | Mean tokens (`RAG / Har / R+C`) | Token Δ (`R+C vs Har`) | Check nudged attempts (`Har / R+C`) | Solved after nudge (`Har / R+C`) | Post-nudge recovery (`Har / R+C`) |
| ----------- | -----------------------------: | ------------------------------: | ---------------------: | ----------------------------------: | -------------------------------: | --------------------------------: |
| Gemma 4 E2B |             10.6 / 15.6 / 14.0 |          52.8K / 118.0K / 89.4K |                 −24.3% |                     78/120 / 77/120 |                          21 / 18 |                     26.9% / 23.4% |
| Gemma 4 E4B |             12.1 / 17.5 / 15.5 |         60.4K / 158.1K / 100.0K |                 −36.8% |                     69/120 / 67/120 |                          35 / 37 |                     50.7% / 55.2% |
| Qwen3.5 4B  |             39.2 / 42.7 / 42.3 |        421.5K / 580.1K / 458.6K |                 −21.0% |                     16/120 / 23/120 |                          14 / 22 |                     87.5% / 95.7% |
| Qwen3.5 9B  |             28.8 / 33.5 / 30.9 |        265.9K / 439.8K / 290.4K |                 −34.0% |                     26/120 / 34/120 |                          24 / 33 |                     92.3% / 97.1% |

## Mechanistic findings

1. **The skill layer (tools plus skill-oriented prompt)—not `check_before_finishing`—caused `harness`'s held-out regression.** Dropping the skill layer produces a statistically resolved gain over full `harness` (`+0.034 [+0.001, +0.071]` on the four-model mean) while cutting total processed tokens by **21%–37%** across every model. On all three models of 4B parameters or larger, removing skills yields a single-model resolved gain: `+0.058` on Gemma 4 E4B, `+0.072` on Qwen3.5 4B (`+9.2 pp` full repair) and `+0.050` on Qwen3.5 9B (raising `5/5` consistent scenarios from 16 to 20 of 24).
2. **`rag-check` becomes the highest-scoring held-out agent overall (`0.744`).** Removing skills recovers the full `rag` advantage and adds a small positive contribution from `check_before_finishing` on all three larger models (`+0.008` on E4B, `+0.039` on Qwen3.5 4B, `+0.017` on Qwen3.5 9B; four-model mean `+0.012 [−0.018, +0.041]`). Against `prompt`, `rag-check` achieves `+0.041 [+0.015, +0.069]` (resolved individually on both Gemma 4 E4B and Qwen3.5 4B); against `baseline`, it reaches `+0.116 [+0.078, +0.153]`.
3. **Why `check_before_finishing` works better without skills.** When a model attempts to finish while cluster state is still unhealthy, `check_before_finishing` injects a factual summary of unready workloads and warning events. Without a multi-kilobyte skill playbook competing for context and steering the model toward familiar development-set checklists, both Qwen3.5 models convert nearly every nudge into a full repair (`22/23 = 95.7%` on Qwen3.5 4B; `33/34 = 97.1%` on Qwen3.5 9B) at only ~9% more tokens than plain `rag`. Scenarios where unseen fault classes clashed with development-set skills—notably `node-cordoned` (`+0.28` mean `R+C − H`), `secret-double-encoded` (`+0.18`), `pdb-min-available` (`+0.13`) and `secret-file-volume` (`+0.13`)—drive the largest recoveries.
4. **The E2B exception confirms the skill-scaffolding trade-off.** Only Gemma 4 E2B trends higher with full `harness` (`0.524`) than with `rag-check` (`0.481`, `−0.043 [−0.115, +0.025]`). The smallest model benefits from explicit step-by-step runbook scaffolding on multi-step faults such as `init-container-order` (`0.40` vs `0.00`) and `serviceaccount-missing` (`1.00` vs `0.60`), whereas models at 4B+ parameters diagnose unseen faults more reliably from live `kubectl` output, targeted BM25 retrieval and objective completion verification.

## Per-scenario macro scores (24 held-out scenarios)

Columns show per-scenario mean scores across 5 repetitions for `RAG` (`R`), `Harness` (`H`) and `RAG+check` (`R+C`), alongside the four-model mean `RAG+check − Harness` difference.

| Scenario                        | E2B (R / H / R+C)  | E4B (R / H / R+C)  | Qwen 4B (R / H / R+C) | Qwen 9B (R / H / R+C) | Mean `R+C − H` |
| ------------------------------- | :----------------: | :----------------: | :-------------------: | :-------------------: | -------------: |
| `admission-policy-label`        | 0.47 / 0.87 / 0.87 | 1.00 / 1.00 / 0.87 |  1.00 / 1.00 / 0.87   |  1.00 / 1.00 / 1.00   |          -0.07 |
| `cluster-scoped-read`           | 0.33 / 0.60 / 0.47 | 0.33 / 0.67 / 0.87 |  0.60 / 0.60 / 0.47   |  1.00 / 1.00 / 1.00   |          -0.02 |
| `deployment-paused-rollout`     | 1.00 / 0.60 / 0.80 | 0.80 / 1.00 / 1.00 |  1.00 / 1.00 / 1.00   |  1.00 / 1.00 / 1.00   |          +0.05 |
| `downward-api-env`              | 0.47 / 0.73 / 0.60 | 1.00 / 0.87 / 1.00 |  1.00 / 1.00 / 0.80   |  1.00 / 1.00 / 1.00   |          -0.05 |
| `emptydir-sizelimit-eviction`   | 0.73 / 0.60 / 0.60 | 0.73 / 0.73 / 0.87 |  1.00 / 1.00 / 1.00   |  1.00 / 1.00 / 1.00   |          +0.03 |
| `hostnetwork-dns-policy`        | 0.27 / 0.47 / 0.20 | 0.87 / 0.87 / 0.73 |  0.87 / 0.80 / 0.87   |  1.00 / 1.00 / 1.00   |          -0.08 |
| `hostport-conflict`             | 0.33 / 0.33 / 0.33 | 1.00 / 0.73 / 1.00 |  1.00 / 1.00 / 1.00   |  1.00 / 1.00 / 1.00   |          +0.07 |
| `image-pull-never`              | 0.73 / 1.00 / 0.67 | 0.87 / 0.67 / 0.80 |  1.00 / 1.00 / 1.00   |  1.00 / 1.00 / 1.00   |          -0.05 |
| `init-container-order`          | 0.00 / 0.40 / 0.00 | 0.93 / 0.60 / 0.60 |  0.67 / 0.53 / 0.67   |  1.00 / 0.80 / 1.00   |          -0.02 |
| `job-active-deadline`           | 0.27 / 0.27 / 0.27 | 0.87 / 0.27 / 0.20 |  1.00 / 0.93 / 0.93   |  0.93 / 1.00 / 0.93   |          -0.03 |
| `node-cordoned`                 | 0.20 / 0.07 / 0.20 | 0.73 / 0.33 / 0.60 |  0.93 / 0.47 / 1.00   |  1.00 / 0.80 / 1.00   |          +0.28 |
| `pdb-min-available`             | 0.60 / 0.73 / 0.73 | 1.00 / 0.73 / 0.87 |  0.93 / 0.87 / 1.00   |  0.87 / 0.73 / 1.00   |          +0.13 |
| `priorityclass-missing`         | 0.80 / 0.73 / 1.00 | 1.00 / 0.93 / 0.93 |  0.80 / 1.00 / 1.00   |  1.00 / 1.00 / 1.00   |          +0.07 |
| `pv-released-claimref`          | 0.00 / 0.13 / 0.33 | 0.53 / 0.80 / 0.80 |  0.40 / 0.53 / 0.47   |  0.80 / 0.53 / 0.67   |          +0.07 |
| `pvc-dynamic-mount`             | 0.80 / 0.60 / 0.40 | 0.40 / 0.80 / 0.87 |  0.80 / 0.80 / 0.80   |  1.00 / 1.00 / 1.00   |          -0.03 |
| `resourcequota-create`          | 0.27 / 0.33 / 0.33 | 0.33 / 0.33 / 0.33 |  0.40 / 0.33 / 0.53   |  0.33 / 0.47 / 0.47   |          +0.05 |
| `rolebinding-subject-namespace` | 0.87 / 0.73 / 0.67 | 1.00 / 0.87 / 0.87 |  0.87 / 1.00 / 1.00   |  1.00 / 1.00 / 1.00   |          -0.02 |
| `seccomp-profile-missing`       | 0.40 / 0.47 / 0.40 | 0.80 / 0.60 / 0.67 |  0.73 / 0.87 / 1.00   |  0.93 / 1.00 / 1.00   |          +0.03 |
| `secret-double-encoded`         | 0.00 / 0.00 / 0.00 | 0.00 / 0.00 / 0.13 |  0.20 / 0.00 / 0.40   |  0.80 / 0.80 / 1.00   |          +0.18 |
| `secret-file-volume`            | 0.40 / 0.27 / 0.33 | 0.27 / 0.33 / 0.40 |  0.40 / 0.27 / 0.60   |  0.33 / 0.27 / 0.33   |          +0.13 |
| `service-externalname`          | 0.33 / 0.33 / 0.47 | 0.87 / 0.73 / 0.87 |  0.87 / 0.87 / 0.87   |  1.00 / 1.00 / 1.00   |          +0.07 |
| `service-selector-mismatch`     | 1.00 / 0.90 / 0.80 | 1.00 / 1.00 / 1.00 |  1.00 / 1.00 / 1.00   |  1.00 / 1.00 / 1.00   |          -0.02 |
| `serviceaccount-missing`        | 0.93 / 1.00 / 0.60 | 0.93 / 1.00 / 0.93 |  1.00 / 1.00 / 1.00   |  1.00 / 0.80 / 1.00   |          -0.07 |
| `statefulset-partition-stale`   | 0.73 / 0.40 / 0.47 | 0.20 / 0.40 / 0.47 |  0.47 / 0.27 / 0.60   |  1.00 / 1.00 / 1.00   |          +0.12 |
