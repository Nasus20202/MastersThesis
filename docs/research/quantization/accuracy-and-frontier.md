# Accuracy, iso-VRAM frontier and 2-bit failure modes

This file details the paired accuracy contrasts across all 15 checkpoints, the Gemma 4 E4B QAT-versus-PTQ comparison, the cross-model iso-VRAM Pareto analysis, the distinct 2-bit failure modes, and the complete 24-scenario score matrix.

## 1. Four-bit retention relative to 8-bit (`Q8_0`)

Across the four primary model families (`QAT-Q4_K_XL` for Gemma 4, `Q4_K_M` for Qwen3.5), 4-bit quantization preserves **96.2%** of `Q8_0` held-out macro score (`0.703` vs `0.731`; paired four-model mean `Q4 − Q8_0 = −0.027 [−0.061, +0.006]`; full-repair rate `−3.5 pp [−7.7, +0.4]`). None of the five 4-bit vs 8-bit macro-score contrasts excludes zero:

| Model       | 4-bit Checkpoint | 4-bit GiB | Q8_0 GiB | Weight saving | 4-bit Macro | Q8_0 Macro | Retention | Paired `Q4 − Q8` Macro  | Paired `Q4 − Q8` Full |
| ----------- | ---------------- | --------: | -------: | ------------: | ----------: | ---------: | --------: | ----------------------- | --------------------- |
| Gemma 4 E2B | `QAT-Q4_K_XL`    |      2.44 |     4.70 |        −48.1% |       0.458 |      0.486 |     94.3% | −0.028 [−0.131, +0.072] | −4.2 pp [−15.8, +7.5] |
| Gemma 4 E4B | `QAT-Q4_K_XL`    |      3.93 |     7.63 |        −48.5% |       0.650 |      0.700 |     92.9% | −0.050 [−0.117, +0.014] | −3.3 pp [−13.3, +6.7] |
| Gemma 4 E4B | `PTQ-Q4_K_XL`    |      4.77 |     7.63 |        −37.4% |       0.639 |      0.700 |     91.3% | −0.061 [−0.142, +0.011] | −4.2 pp [−14.2, +5.8] |
| Qwen3.5 4B  | `Q4_K_M`         |      2.64 |     4.29 |        −38.5% |       0.767 |      0.801 |     95.7% | −0.035 [−0.097, +0.029] | −9.2 pp [−18.3, +0.0] |
| Qwen3.5 9B  | `Q4_K_M`         |      5.47 |     9.11 |        −40.0% |       0.939 |      0.936 |    100.3% | +0.003 [−0.033, +0.033] | +2.5 pp [−1.7, +6.7]  |

Only Qwen3.5 4B shows a borderline full-repair gap (`64.2%` vs `73.3%`, `−9.2 pp [−18.3, +0.0]`) alongside slightly shorter episodes at 8-bit (`36.5` vs `40.3` turns). At 9B scale, `Q4_K_M` (`0.939`, `111/120` full, `19` `5/5`-consistent scenarios) is empirically indistinguishable from `Q8_0` (`0.936`, `108/120` full, `17` `5/5`-consistent scenarios) while cutting weight size by `3.65 GiB`.

## 2. QAT versus PTQ on Gemma 4 E4B

| Precision | QAT Checkpoint (`GiB`) | PTQ Checkpoint (`GiB`) | Size Δ (`QAT − PTQ`) | QAT Macro (Full) | PTQ Macro (Full) | Paired `QAT − PTQ` Macro | Paired `QAT − PTQ` Full |
| --------- | ---------------------- | ---------------------- | -------------------: | ---------------: | ---------------: | ------------------------ | ----------------------- |
| 4-bit     | `QAT-Q4_K_XL` (3.93)   | `PTQ-Q4_K_XL` (4.77)   |       −0.85 (−17.8%) |   0.650 (64/120) |   0.639 (63/120) | +0.011 [−0.056, +0.078]  | +0.8 pp [−7.5, +9.2]    |
| 2-bit     | `QAT-Q2_K_XL` (3.00)   | `PTQ-Q2_K_XL` (3.50)   |       −0.50 (−14.3%) |    0.194 (0/120) |    0.233 (4/120) | −0.039 [−0.097, +0.000]  | −3.3 pp [−9.2, +0.0]    |

- **At 4-bit, QAT buys memory compression rather than accuracy headroom.** Because Google's QAT checkpoint tolerates tighter dynamic bit allocation without keeping as many sensitive tensors at `Q6_K`/`Q8_0`, Unsloth's `QAT-Q4_K_XL` is `0.85 GiB` smaller than `PTQ-Q4_K_XL` while achieving essentially identical repair accuracy (`0.650` vs `0.639`) and slightly higher MTP acceptance (`55.4%` vs `52.9%`).
- **At 2-bit, QAT does not rescue agentic Kubernetes repair.** Both QAT-Q2 (`0/120` full) and PTQ-Q2 (`4/120` full) collapse; QAT-Q2's more aggressive ternary (`TQ2_0`) packing on embeddings yields a `0.50 GiB` smaller file but zero full repairs.

## 3. Cross-model iso-VRAM comparisons and Pareto frontier

Comparing checkpoints at matched or lower GGUF weight footprints (`S = 24` paired bootstrap):

| Comparison (`A` vs `B`)                                  | Footprint (`A` vs `B`) | Macro (`A` vs `B`) | Paired Macro Δ (`A − B`)    | Paired Full Δ (`A − B`)     |
| -------------------------------------------------------- | ---------------------: | -----------------: | --------------------------- | --------------------------- |
| Qwen3.5 4B `Q2` vs Gemma 4 E2B `QAT-Q2`                  |       1.98 vs 2.04 GiB |     0.486 vs 0.194 | **+0.292 [+0.161, +0.436]** | **+35.0 pp [+20.8, +50.0]** |
| Qwen3.5 4B `Q2` vs Gemma 4 E2B `QAT-Q4`                  |       1.98 vs 2.44 GiB |     0.486 vs 0.458 | +0.028 [−0.081, +0.131]     | +5.8 pp [−8.3, +19.2]       |
| Qwen3.5 4B `Q2` vs Gemma 4 E2B `Q8_0`                    |       1.98 vs 4.70 GiB |     0.486 vs 0.486 | +0.000 [−0.111, +0.111]     | +1.7 pp [−10.8, +14.2]      |
| Qwen3.5 4B `Q4` vs Gemma 4 E4B `Q8_0`                    |       2.64 vs 7.63 GiB |     0.767 vs 0.700 | +0.067 [−0.017, +0.156]     | +7.5 pp [−5.0, +20.0]       |
| Qwen3.5 9B `Q2` vs Qwen3.5 4B `Q4` (same family)         |       4.14 vs 2.64 GiB |     0.678 vs 0.767 | **−0.089 [−0.175, −0.008]** | −7.5 pp [−19.2, +3.3]       |
| Qwen3.5 9B `Q2` vs Gemma 4 E4B `QAT-Q4`                  |       4.14 vs 3.93 GiB |     0.678 vs 0.650 | +0.028 [−0.075, +0.125]     | +3.3 pp [−11.7, +17.5]      |
| Qwen3.5 9B `Q3` vs Qwen3.5 4B `Q8_0` (iso-VRAM ~4.4 GiB) |       4.50 vs 4.29 GiB |     0.853 vs 0.801 | +0.051 [−0.017, +0.122]     | +5.8 pp [−3.3, +15.0]       |
| Qwen3.5 9B `Q3` vs Qwen3.5 4B `Q4`                       |       4.50 vs 2.64 GiB |     0.853 vs 0.767 | **+0.086 [+0.014, +0.158]** | **+15.0 pp [+5.0, +25.0]**  |
| Qwen3.5 9B `Q3` vs Gemma 4 E4B `Q8_0`                    |       4.50 vs 7.63 GiB |     0.853 vs 0.700 | **+0.153 [+0.081, +0.233]** | **+22.5 pp [+9.2, +35.8]**  |
| Qwen3.5 9B `Q4` vs Qwen3.5 4B `Q8_0`                     |       5.47 vs 4.29 GiB |     0.939 vs 0.801 | **+0.138 [+0.063, +0.231]** | **+19.2 pp [+10.0, +29.2]** |

Three practical deployment rules follow directly from Figure 2 and the table above:

1. **Never drop a larger model to 2-bit when a smaller model fits at 4-bit.** Qwen3.5 4B `Q4_K_M` (`2.64 GiB`, `0.767`) beats Qwen3.5 9B `UD-Q2_K_XL` (`4.14 GiB`, `0.678`) by `+0.089 [+0.008, +0.175]` while using 36% less weight memory and running fewer turns (`40.3` vs `42.6`).
2. **At 3-bit and above, parameter count beats higher bit-width.** Near the `4.3–4.5 GiB` budget, Qwen3.5 9B `Q3_K_M` (`0.853`, `95/120` full, `13` `5/5`-consistent scenarios) outperforms Qwen3.5 4B `Q8_0` (`0.801`, `88/120` full, `8` `5/5`-consistent) while requiring fewer turns (`31.2` vs `36.5`) and 27% fewer tokens (`29.8M` vs `40.9M`). Adding `0.96 GiB` to reach Qwen3.5 9B `Q4_K_M` (`5.47 GiB`) captures another `+0.086 [+0.033, +0.147]` to `0.939` (`111/120` full).
3. **Architecture dominates quantization across families.** Qwen3.5 4B `Q2` (`1.98 GiB`) ties Gemma 4 E2B `Q8_0` (`4.70 GiB`, `0.486` vs `0.486`), and Qwen3.5 4B `Q4` (`2.64 GiB`, `0.767`) exceeds Gemma 4 E4B `Q8_0` (`7.63 GiB`, `0.700`). Every point on the global Pareto frontier belongs to Qwen3.5 (`4B Q2 → 4B Q4 → 4B Q8 → 9B Q3 → 9B Q4`).

## 4. Distinct 2-bit failure modes

Inspecting the 600 attempts across the five 2-bit checkpoints reveals three sharply different failure regimes:

- **Tool-calling collapse (Gemma 4 E2B QAT-Q2, `0.194`, `0/120` full):** In `119/120` attempts the model emits zero tool calls, responding with a single-turn generic prose explanation and stopping immediately (`mean turns = 1.0`). The `0.194` macro score equals the untouched baseline partial-credit floor (`14/72` non-destructive grading assertions that already pass prior to any cluster modification).
- **Remediation collapse (Gemma 4 E4B QAT-Q2 `0.194`, `0/120` full; E4B PTQ-Q2 `0.233`, `4/120` full):** Both checkpoints retain valid JSON tool syntax (`119/120` and `117/120` attempts invoke `bash`, averaging `4.8` and `6.2` calls) and run basic `kubectl get`/`describe` queries, but fail to synthesize working manifest fixes—E4B QAT-Q2 never repairs a single attempt, while PTQ-Q2 solves only 4 (`service-selector-mismatch` 3/5, `serviceaccount-missing` 1/5).
- **Graceful multi-turn degradation (Qwen3.5 4B Q2 `0.486`, `42/120` full; Qwen3.5 9B Q2 `0.678`, `68/120` full):** Both retain full multi-turn tool execution (`120/120` attempts, `45.3` and `42.8` calls/attempt), with errors shifting toward 50-turn exhaustion (`66/120` unsolved turn-limit endings on 4B Q2 plus 1 genuine 1,800 s timeout on `pvc-dynamic-mount` at turn 50; `47/120` unsolved turn-limit endings on 9B Q2).

## 5. Per-scenario macro scores (24 held-out scenarios)

| Scenario                        | E2B (Q2 / Q4 / Q8) | E4B (QAT2 / PTQ2 / QAT4 / PTQ4 / Q8) | Qwen 4B (Q2 / Q4 / Q8) | Qwen 9B (Q2 / Q3 / Q4 / Q8) |
| ------------------------------- | :----------------: | :----------------------------------: | :--------------------: | :-------------------------: |
| `admission-policy-label`        | 0.33 / 0.47 / 0.47 |   0.33 / 0.33 / 0.87 / 0.87 / 0.87   |   0.87 / 0.87 / 1.00   |  1.00 / 1.00 / 1.00 / 1.00  |
| `cluster-scoped-read`           | 0.33 / 0.47 / 0.33 |   0.33 / 0.33 / 0.47 / 0.33 / 0.73   |   0.47 / 0.60 / 0.87   |  0.73 / 1.00 / 1.00 / 0.87  |
| `deployment-paused-rollout`     | 0.00 / 1.00 / 1.00 |   0.00 / 0.00 / 0.80 / 0.80 / 1.00   |   0.67 / 1.00 / 1.00   |  0.60 / 1.00 / 1.00 / 1.00  |
| `downward-api-env`              | 0.33 / 0.33 / 0.87 |   0.33 / 0.33 / 0.87 / 1.00 / 1.00   |   0.47 / 0.67 / 0.87   |  0.73 / 1.00 / 1.00 / 1.00  |
| `emptydir-sizelimit-eviction`   | 0.33 / 0.33 / 0.60 |   0.33 / 0.33 / 0.60 / 0.60 / 0.73   |   0.80 / 1.00 / 1.00   |  1.00 / 0.80 / 0.80 / 1.00  |
| `hostnetwork-dns-policy`        | 0.33 / 0.33 / 0.60 |   0.33 / 0.33 / 0.87 / 0.73 / 0.60   |   0.27 / 1.00 / 0.87   |  0.60 / 1.00 / 0.87 / 0.87  |
| `hostport-conflict`             | 0.33 / 0.33 / 0.40 |   0.33 / 0.33 / 0.87 / 1.00 / 0.93   |   0.67 / 1.00 / 0.93   |  0.73 / 1.00 / 1.00 / 1.00  |
| `image-pull-never`              | 0.33 / 0.67 / 0.47 |   0.33 / 0.33 / 0.73 / 0.47 / 0.87   |   0.87 / 1.00 / 0.80   |  1.00 / 1.00 / 1.00 / 0.87  |
| `init-container-order`          | 0.00 / 0.00 / 0.67 |   0.00 / 0.00 / 0.60 / 0.20 / 0.80   |   0.00 / 0.80 / 0.67   |  0.80 / 0.93 / 1.00 / 1.00  |
| `job-active-deadline`           | 0.33 / 0.27 / 0.33 |   0.33 / 0.33 / 0.53 / 0.33 / 0.33   |   0.33 / 0.80 / 1.00   |  0.53 / 0.93 / 1.00 / 0.93  |
| `node-cordoned`                 | 0.00 / 0.20 / 0.00 |   0.00 / 0.00 / 0.20 / 0.60 / 0.40   |   0.00 / 0.87 / 1.00   |  0.67 / 0.73 / 1.00 / 1.00  |
| `pdb-min-available`             | 0.33 / 0.87 / 0.60 |   0.33 / 0.33 / 1.00 / 1.00 / 1.00   |   0.33 / 0.80 / 0.87   |  0.47 / 0.87 / 1.00 / 1.00  |
| `priorityclass-missing`         | 0.00 / 0.67 / 0.60 |   0.00 / 0.13 / 0.87 / 0.80 / 0.93   |   1.00 / 1.00 / 1.00   |  1.00 / 1.00 / 1.00 / 1.00  |
| `pv-released-claimref`          | 0.00 / 0.00 / 0.00 |   0.00 / 0.00 / 0.13 / 0.27 / 0.60   |   0.40 / 0.73 / 0.67   |  0.40 / 0.53 / 0.80 / 0.73  |
| `pvc-dynamic-mount`             | 0.00 / 0.60 / 0.00 |   0.00 / 0.00 / 0.60 / 0.60 / 0.60   |   0.00 / 0.80 / 0.80   |  0.20 / 0.80 / 1.00 / 1.00  |
| `resourcequota-create`          | 0.00 / 0.27 / 0.33 |   0.00 / 0.00 / 0.33 / 0.47 / 0.33   |   0.13 / 0.40 / 0.47   |  0.27 / 0.20 / 0.60 / 0.47  |
| `rolebinding-subject-namespace` | 0.33 / 0.60 / 0.87 |   0.33 / 0.33 / 0.87 / 0.60 / 0.60   |   0.67 / 1.00 / 1.00   |  1.00 / 1.00 / 1.00 / 1.00  |
| `seccomp-profile-missing`       | 0.33 / 0.40 / 0.47 |   0.33 / 0.33 / 0.67 / 0.73 / 0.67   |   0.47 / 0.60 / 0.87   |  0.80 / 1.00 / 1.00 / 1.00  |
| `secret-double-encoded`         | 0.00 / 0.00 / 0.00 |   0.00 / 0.00 / 0.13 / 0.27 / 0.13   |   0.20 / 0.33 / 0.07   |  0.40 / 0.60 / 1.00 / 1.00  |
| `secret-file-volume`            | 0.33 / 0.27 / 0.27 |   0.33 / 0.33 / 0.47 / 0.33 / 0.33   |   0.13 / 0.33 / 0.13   |  0.27 / 0.40 / 0.47 / 0.73  |
| `service-externalname`          | 0.33 / 0.33 / 0.47 |   0.33 / 0.33 / 1.00 / 1.00 / 1.00   |   0.33 / 0.73 / 0.87   |  0.73 / 1.00 / 1.00 / 1.00  |
| `service-selector-mismatch`     | 0.00 / 1.00 / 1.00 |   0.00 / 0.60 / 1.00 / 1.00 / 1.00   |   1.00 / 1.00 / 0.90   |  1.00 / 1.00 / 1.00 / 1.00  |
| `serviceaccount-missing`        | 0.00 / 1.00 / 0.80 |   0.00 / 0.20 / 0.87 / 1.00 / 0.93   |   1.00 / 0.73 / 1.00   |  1.00 / 1.00 / 1.00 / 1.00  |
| `statefulset-partition-stale`   | 0.33 / 0.60 / 0.53 |   0.33 / 0.33 / 0.27 / 0.33 / 0.40   |   0.60 / 0.33 / 0.60   |  0.33 / 0.67 / 1.00 / 1.00  |
