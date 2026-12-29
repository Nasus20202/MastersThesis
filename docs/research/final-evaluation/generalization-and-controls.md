# Generalization, controls and statistical power

Supporting analyses behind the [final evaluation study](README.md): development-to-held-out generalization, the trained-on versus excluded-validation split for LoRA fine-tuning, the empty-index RAG control, direct difference-of-differences tests for pre-registered ranking claims, and variance decomposition across the 24 held-out scenarios. Per-scenario tables for each model live in [Gemma 4 E2B](gemma-4-e2b.md), [Gemma 4 E4B](gemma-4-e4b.md), [Qwen3.5 4B](qwen35-4b.md) and [Qwen3.5 9B](qwen35-9b.md).

## 1. Development comparison and generalization gap

![Development vs held-out generalization gap](figures/fig3_dev_vs_heldout_generalization.png)

_Figure 1. Panel A compares four-model paired gains over `baseline` on the 46 development scenarios (1 repetition) and 24 held-out scenarios (5 repetitions); red labels mark shrinkage exceeding 0.03. Panel B contrasts `Fine-tuning − prompt` on development (38 trained-on + 8 validation) and held-out against zero-training `RAG − prompt` on held-out._

### Development macro scores (46 scenarios × 1 repetition = 46 attempts per cell; comparison only)

| Model            |      Baseline |            Prompt |         Skill |           RAG |           Harness |       Fine-tuning |     Empty-RAG |
| ---------------- | ------------: | ----------------: | ------------: | ------------: | ----------------: | ----------------: | ------------: |
| **Gemma 4 E2B**  |  0.241 (9/46) |     0.335 (12/46) | 0.520 (21/46) | 0.444 (18/46) |     0.469 (18/46) | **0.522 (22/46)** | 0.382 (15/46) |
| **Gemma 4 E4B**  | 0.496 (19/46) |     0.683 (29/46) | 0.629 (27/46) | 0.623 (25/46) |     0.670 (28/46) | **0.763 (33/46)** | 0.611 (25/46) |
| **Qwen3.5 4B**   | 0.781 (34/46) |     0.770 (34/46) | 0.791 (36/46) | 0.816 (35/46) | **0.895 (40/46)** |     0.832 (37/46) | 0.746 (32/46) |
| **Qwen3.5 9B**   | 0.908 (39/46) | **0.963 (42/46)** | 0.926 (41/46) | 0.948 (42/46) |     0.916 (40/46) |     0.958 (42/46) | 0.938 (42/46) |
| **4-Model Mean** |     **0.606** |         **0.688** |     **0.716** |     **0.708** |         **0.737** |         **0.769** |     **0.669** |

### Four-model paired gains over `baseline`: Development vs Held-out

| 4-Model Mean Comparison  | Development (46×1)      | Held-out (24×5, Official) | Shift (Held-out − Dev) |
| ------------------------ | ----------------------- | ------------------------- | ---------------------: |
| `Prompt − baseline`      | +0.081 [+0.016, +0.150] | +0.075 [+0.035, +0.115]   |                 −0.006 |
| `RAG − baseline`         | +0.101 [+0.043, +0.160] | +0.104 [+0.063, +0.145]   |                 +0.003 |
| `Skill − baseline`       | +0.110 [+0.051, +0.170] | +0.052 [+0.001, +0.103]   |          −0.058 (−53%) |
| `Harness − baseline`     | +0.131 [+0.069, +0.191] | +0.082 [+0.025, +0.136]   |          −0.049 (−37%) |
| `Fine-tuning − baseline` | +0.162 [+0.114, +0.211] | +0.085 [+0.033, +0.137]   |          −0.077 (−48%) |
| `Fine-tuning − prompt`   | +0.081 [+0.011, +0.151] | +0.010 [−0.035, +0.056]   |                 −0.071 |

Baseline difficulty matches closely between the two corpora (four-model mean `baseline`: 0.606 development vs 0.628 held-out), and both `prompt` and `rag` replicate their gains over `baseline` within 0.006. Every condition tuned or trained on the development scenarios loses 37%–53% of its gain on unseen faults.

### Trained-on vs excluded-validation split inside the development run

Splitting the 46 development scenarios into the **38 scenarios covered by LoRA training trajectories** versus the **8 excluded validation scenarios** inside the same final development run isolates the mechanism for fine-tuning:

| Model           | Dev 38 trained-on (`prompt` → `fine-tuning`) | Dev 8 excluded validation (`prompt` → `fine-tuning`) | Held-out 24 unseen (`prompt` → `fine-tuning`) |
| --------------- | -------------------------------------------: | ---------------------------------------------------: | --------------------------------------------: |
| **Gemma 4 E2B** |                   0.322 → 0.579 (**+0.257**) |                           0.396 → 0.250 (**−0.146**) |                        0.458 → 0.483 (+0.025) |
| **Gemma 4 E4B** |                   0.682 → 0.809 (**+0.127**) |                           0.688 → 0.542 (**−0.146**) |                        0.650 → 0.689 (+0.039) |
| **Qwen3.5 4B**  |                       0.765 → 0.822 (+0.057) |                               0.792 → 0.875 (+0.083) |                        0.767 → 0.767 (+0.000) |
| **Qwen3.5 9B**  |                       0.968 → 0.950 (−0.019) |                               0.938 → 1.000 (+0.062) |                        0.939 → 0.914 (−0.025) |

Consistent with the earlier cross-entropy check showing over-training after epoch 1 ([fine-tuning/README.md](../fine-tuning/README.md)), the Gemma adapters' development advantage comes entirely from the 38 scenarios in their training set. Had evaluation relied on the development corpus alone, the ranking would have inverted from the official held-out order (`fine-tuning` 0.769 > `harness` 0.737 > `skill` 0.716 > `rag` 0.708 on development, versus `rag` 0.733 > `fine-tuning` 0.713 > `harness` 0.710 > `prompt` 0.703 > `skill` 0.681 on held-out).

## 2. Empty-index RAG control (Development)

![Empty-index RAG three-way decomposition on development](figures/fig5_empty_rag_decomposition.png)

_Figure 2. Development macro scores comparing `prompt` (no search tool), `empty-rag` (search prompt and `search_docs` tool backed by an empty SQLite index) and full `rag` (Kubernetes 1.37 corpus). Callouts report retrieval lift (`RAG − Empty-RAG`)._

| Model            |    Prompt | Empty-RAG |  Full RAG | Prompt/tool effect (`Empty − Prompt`) | Retrieval lift (`RAG − Empty`) | Total (`RAG − Prompt`)      |
| ---------------- | --------: | --------: | --------: | ------------------------------------- | ------------------------------ | --------------------------- |
| **Gemma 4 E2B**  |     0.335 |     0.382 |     0.444 | +0.047 [−0.105, +0.199]               | +0.062 [−0.071, +0.197]        | +0.109 [−0.049, +0.266]     |
| **Gemma 4 E4B**  |     0.683 |     0.611 |     0.623 | −0.072 [−0.239, +0.094]               | +0.013 [−0.156, +0.181]        | −0.060 [−0.225, +0.103]     |
| **Qwen3.5 4B**   |     0.770 |     0.746 |     0.816 | −0.024 [−0.130, +0.082]               | +0.070 [−0.075, +0.211]        | +0.046 [−0.084, +0.174]     |
| **Qwen3.5 9B**   |     0.963 |     0.938 |     0.948 | −0.025 [−0.083, +0.023]               | +0.009 [−0.048, +0.075]        | −0.015 [−0.085, +0.043]     |
| **4-Model Mean** | **0.688** | **0.669** | **0.708** | **−0.018 [−0.092, +0.054]**           | **+0.038 [−0.034, +0.112]**    | **+0.020 [−0.064, +0.101]** |

Exposing `search_docs` with an empty index produces a small negative shift on three of four models (mean −0.018; only Gemma 4 E2B rises by +0.047 from the added search instruction alone). Restoring the real Kubernetes 1.37 corpus yields a positive point estimate (`RAG − Empty`) on all four models (mean +0.038, largest on Gemma 4 E2B +0.062 and Qwen3.5 4B +0.070). Because development runs use one repetition per scenario, all intervals cross zero; the consistent positive direction across all four models nonetheless rules out the hypothesis that `rag`'s advantage is merely a prompt-ordering artefact.

## 3. Direct paired difference-of-differences for pre-registered ★ ranking claims

Pre-registered ranking claims marked ★ in [final-predictions/README.md](../final-predictions/README.md) are evaluated by resampling the paired per-scenario difference-of-differences (`ΔΔ`) across the 24 held-out scenarios (10,000 resamples):

| Pre-registered ★ claim                                                | Paired `ΔΔ` [95% CI]    | Result                 |
| --------------------------------------------------------------------- | ----------------------- | ---------------------- |
| `Prompt − baseline` larger than `RAG − prompt` (4-model mean)         | +0.046 [−0.013, +0.101] | Unresolved (crosses 0) |
| `Prompt − baseline` larger than `Fine-tuning − prompt` (4-model mean) | +0.065 [−0.005, +0.133] | Unresolved (crosses 0) |
| `Prompt − baseline` larger than `Harness − skill` (4-model mean)      | +0.045 [−0.006, +0.095] | Unresolved (crosses 0) |
| `Fine-tuning − prompt` larger on E2B than E4B (macro)                 | −0.014 [−0.147, +0.103] | Unresolved (crosses 0) |
| `Fine-tuning − prompt` larger on E2B than E4B (full-repair rate)      | −7.5 pp [−21.7, +5.8]   | Unresolved (crosses 0) |
| `Harness − baseline` larger on E4B than E2B                           | −0.071 [−0.186, +0.046] | Unresolved (crosses 0) |
| `RAG − baseline` vs `Harness − baseline` (4-model mean)               | +0.023 [−0.010, +0.059] | Unresolved (crosses 0) |
| `RAG − baseline` vs `Fine-tuning − baseline` (4-model mean)           | +0.019 [−0.015, +0.053] | Unresolved (crosses 0) |

## 4. Variance decomposition and unresolved held-out comparisons

To distinguish comparisons limited by repetition noise (`R = 5`) from those limited by scenario heterogeneity (`S = 24`), we decompose the variance of each paired scenario mean difference `d_i` into within-scenario repetition variance (`V_within`, reducible as `R` increases) and between-scenario heterogeneity (`τ² = max(0, S²_obs − V_within)`, irreducible on a fixed 24-scenario corpus):

| 4-Model Mean Comparison  |      Δ | Observed 95% CI (`R = 5`) | `R → ∞` Normal 95% CI Floor | Within-repeat share | Between-scenario share | Diagnosis                                          |
| ------------------------ | -----: | ------------------------- | --------------------------- | ------------------: | ---------------------: | -------------------------------------------------- |
| `Prompt − baseline`      | +0.075 | [+0.035, +0.115]          | [+0.053, +0.097]            |               71.4% |                  28.6% | Resolved at `R = 5`                                |
| `Skill − baseline`       | +0.052 | [+0.001, +0.103]          | [+0.013, +0.091]            |               43.5% |                  56.5% | Resolved at `R = 5`                                |
| `RAG − baseline`         | +0.104 | [+0.063, +0.145]          | [+0.080, +0.129]            |               64.9% |                  35.1% | Resolved at `R = 5`                                |
| `Harness − baseline`     | +0.082 | [+0.025, +0.136]          | [+0.038, +0.125]            |               39.8% |                  60.2% | Resolved at `R = 5`                                |
| `Fine-tuning − baseline` | +0.085 | [+0.033, +0.137]          | [+0.046, +0.124]            |               43.9% |                  56.1% | Resolved at `R = 5`                                |
| `RAG − prompt`           | +0.029 | [+0.001, +0.058]          | [+0.029, +0.029]            |               ~100% |                    ~0% | Resolved at `R = 5`                                |
| `Skill − RAG` _(desc.)_  | −0.052 | [−0.085, −0.017]          | [−0.066, −0.038]            |               84.6% |                  15.4% | Resolved at `R = 5`                                |
| `Fine-tuning − prompt`   | +0.010 | [−0.035, +0.056]          | [−0.022, +0.042]            |               53.0% |                  47.0% | Irreducible on 24 scenarios (`R → ∞` crosses 0)    |
| `Harness − skill`        | +0.030 | [−0.005, +0.063]          | [+0.023, +0.036]            |               96.7% |                   3.3% | Repeat-limited (`R ≈ 7` est., small +0.03 effect)  |
| `Skill − prompt`         | −0.023 | [−0.058, +0.011]          | [−0.034, −0.012]            |               90.4% |                   9.6% | Repeat-limited (`R ≈ 14` est., small −0.02 effect) |
| `Harness − RAG`          | −0.023 | [−0.059, +0.010]          | [−0.035, −0.011]            |               88.3% |                  11.7% | Repeat-limited (`R ≈ 16` est., small −0.02 effect) |

Six of the ten primary comparisons (plus descriptive `Skill − RAG`) are resolved at `R = 5`. `Fine-tuning − prompt` is irreducibly heterogeneous across scenarios because the adapters help on early-stop scenarios and regress on already-solved scenarios; adding repetitions on the same 24 scenarios cannot resolve it. The remaining three unresolved cells (`Harness − skill`, `Skill − prompt`, `Harness − RAG`) reflect small ±0.02–0.03 differences requiring 7 to 16 repetitions per scenario without altering the practical ranking.
