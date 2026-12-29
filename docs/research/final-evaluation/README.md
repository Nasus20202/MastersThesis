# Final evaluation

## Summary

This study runs and analyses the frozen final benchmark on four local models (Gemma 4 E2B, Gemma 4 E4B, Qwen3.5 4B, Qwen3.5 9B) across six adaptation conditions (`baseline`, `prompt`, `skill`, `rag`, `harness`, `fine-tuning`), plus an empty-index RAG control on the development set. All 52 runs (24 held-out × 5 repetitions = 2,880 official attempts; 24 development × 1 repetition = 1,104 comparison attempts; 4 empty-index RAG runs = 184 attempts; 4,168 attempts in total) ran on rented Vast.ai RTX 3090 (24 GB) GPUs with zero unrecovered infrastructure errors, for $19.20 total spend ($18.23 direct run time plus host swaps and retries; $5.63 remaining of the $24.83 budget).

- **All five adaptation methods improve held-out repair over `baseline`, with `rag` highest overall.** On the four-model mean across the 24 unseen held-out scenarios (5 repeats each), every method's paired 95% bootstrap interval lies above zero: `rag` +0.104 (+0.063 to +0.145, macro 0.733), `fine-tuning` +0.085 (+0.033 to +0.137, 0.713), `harness` +0.082 (+0.025 to +0.136, 0.710), `prompt` +0.075 (+0.035 to +0.115, 0.703) and `skill` +0.052 (+0.001 to +0.103, 0.681) over `baseline` (0.628).
- **The original thesis order `baseline < prompt < {skill, RAG} < harness` holds only for `baseline < prompt < RAG`.** `rag` is the only method whose four-model paired interval exceeds `prompt` (+0.029, +0.001 to +0.058), contradicting the conservative pre-registered expectation of little change. `skill` stays slightly below `prompt` (−0.023, −0.058 to +0.011; −0.033 and excluding zero on Qwen3.5 9B) and trails `rag` on all four models (−0.052, −0.085 to −0.017) while processing 23%–40% more tokens. `harness` improves over `skill` on both Gemma models (+0.071 on E2B, +0.089 on E4B) but does not beat `rag` overall (−0.023, −0.059 to +0.010).
- **Failure modes split by model family and determine which adaptation helps.** Base Gemma models fail almost exclusively by stopping early (0/120 turn-limit endings on `baseline` and `prompt`); instructions, retrieval and the Harness completion check reduce early stops and add +0.11 to +0.21. Qwen3.5 4B already runs to the 50-turn limit under `baseline` (40/120), so adding prompts or scaffolding pushes more attempts into turn exhaustion (62/120 on `prompt`, 67/120 on `harness`) without raising the score. Qwen3.5 9B sits near ceiling and peaks under lean `prompt` (0.939, 92.5% full repair, 19/24 scenarios solved 5/5); adding skills or the Harness doubles its turn-limit endings and reduces accuracy.
- **Methods tuned or trained on the development corpus lose 37%–53% of their gain on unseen faults, whereas `prompt` and `rag` replicate without shrinkage.** Four-model gains over `baseline` stay unchanged from development to held-out for `prompt` (+0.081 vs +0.075) and `rag` (+0.101 vs +0.104), but fall for `fine-tuning` (+0.162 to +0.085), `skill` (+0.110 to +0.052) and `harness` (+0.131 to +0.082). Within the development run itself, Gemma fine-tuning gains exclusively on the 38 scenarios it was trained on (+0.257 E2B, +0.127 E4B over `prompt`) and drops below `prompt` on the 8 excluded validation scenarios (−0.146 on both).
- **Cross-family LoRA exchanges early stopping for turn exhaustion, whereas same-family LoRA reduces turns.** Fine-tuning Gemma on Qwen3.5 9B trajectories lifts processed tokens 6.5× to 10.6× over `prompt` (351K–428K tokens/attempt) and sends 59.2% (E2B) and 34.2% (E4B) of held-out attempts to the 50-turn limit. Fine-tuning Qwen3.5 4B on the same teacher cuts tool calls by 6.8 and tokens by 56.1K (−15%) relative to `prompt`, with no macro-score change (0.767 vs 0.767).
- **Empty-index RAG controls separate retrieval from prompt wording, with a caveat on Gemma 4 E4B.** On development, an empty index slightly lowers scores relative to `prompt` on three of four models (mean −0.018), while restoring the Kubernetes 1.37 index raises scores on all four models (mean +0.038, unresolved at 1 repeat). On held-out, however, Gemma 4 E4B calls `search_docs` in only 30% of attempts (36/120, 37 calls), so part of its +0.078 held-out `RAG − prompt` gain occurs on attempts that did not query the index.
- **No additional held-out repetitions are warranted.** Variance decomposition across the 24 held-out scenarios shows that `Fine-tuning − prompt` (+0.010) would still straddle zero at infinite repeats because of between-scenario heterogeneity (47% of variance), while the remaining three unresolved incremental comparisons (`Harness − skill`, `Skill − prompt`, `Harness − RAG`) represent ±0.02–0.03 effects requiring 7 to 16 repetitions to resolve.

## Question

This study answers the four frozen research questions ([research-design.md](../../research-design.md)) on the 24 held-out scenarios, alongside three diagnostic questions:

1. **RQ1.** To what extent do `prompt`, `skill`, `rag`, `harness` and `fine-tuning` improve incident repair macro score compared with `baseline` and with each method's direct reference?
2. **RQ2.** Which methods increase complete repairs (`score = 1.0`) rather than partial recovery (`0 < score < 1`)?
3. **RQ3.** How consistently does each method repair scenarios across five independent repetitions (`5/5`, `1–4/5`, `0/5`)?
4. **RQ4.** What inference-time, tool-call, processed-token, speculative-decoding (MTP) and GPU-cost trade-offs accompany each method?
5. **Predictions and hypothesis.** Which parts of the original thesis order and the pre-registered predictions ([final-predictions/README.md](../final-predictions/README.md)) are supported, unresolved or contradicted?
6. **Mechanisms and generalization.** Why do methods diverge between the 46 development scenarios and the 24 held-out scenarios, and how much of `rag`'s effect comes from retrieved text rather than the search prompt?
7. **Statistical power.** Which unresolved held-out comparisons are limited by repetition noise (`R = 5`) versus scenario heterogeneity (`S = 24`)?

## Method

**Protocol and models.** Every attempt ran in a fresh single-node `kind` cluster (Kubernetes 1.37) inside an isolated Docker sandbox under identical limits: 50 turns, 100 tool calls, 60 s per tool call, 1,800 s per attempt, 8 KiB Bash output cap, 8,192-token response cap and 65,536-token context per slot. Sampling followed vendor settings, with multi-token prediction enabled (`--spec-type draft-mtp`):

- `gemma-4-e2b`: `unsloth/gemma-4-E2B-it-qat-GGUF` (`UD-Q4_K_XL`) and Qwen3.5 9B teacher LoRA (`gemma-4-e2b-lora-qwen35-9b-data`)
- `gemma-4-e4b`: `unsloth/gemma-4-E4B-it-qat-GGUF` (`UD-Q4_K_XL`) and Qwen3.5 9B teacher LoRA (`gemma-4-e4b-lora-qwen35-9b-data`)
- `qwen35-4b`: `unsloth/Qwen3.5-4B-MTP-GGUF` (`Q4_K_M`) and Qwen3.5 9B teacher LoRA (`qwen35-4b-lora-qwen35-9b-data`)
- `qwen35-9b`: `unsloth/Qwen3.5-9B-MTP-GGUF` (`Q4_K_M`) and Qwen3.5 9B teacher LoRA (`qwen35-9b-lora-qwen35-9b-data`)

**Execution and recovery.** All 52 runs served `llama.cpp` CUDA `b10964` on Vast.ai RTX 3090 (24 GB) instances capped at $0.30/h. Core held-out (24 runs × 120 attempts) and development (24 runs × 46 attempts) batches ran via sharded GitHub Actions workflows reusing one GPU per model per phase ([orchestrate-final-run.py](orchestrate-final-run.py)); the four development `empty-rag` runs used the frozen empty SQLite index against a single rented RTX 3090 ([run-empty-rag.py](run-empty-rag.py)). No valid attempt was discarded or re-run; only 15 attempts across three `qwen35-4b` runs lost to transient Vast.ai TCP timeouts were retried and merged (details in [evidence.md](evidence.md)).

**Statistical analysis.** Held-out comparisons use per-scenario means across the 5 repetitions (`S = 24`) as the unit of analysis, with 10,000 seeded percentile bootstrap resamples for single-condition 95% intervals and paired per-scenario differences ([full_analysis.py](full_analysis.py), matching `benchmark/cmd/analyze`). Four-model means average per-scenario values across models before resampling. Ranking claims marked ★ in [final-predictions/README.md](../final-predictions/README.md) are tested with direct paired difference-of-differences 95% bootstrap intervals. No multiple-comparison adjustment is applied: the ten directional four-model mean comparisons are primary, and per-model and `Skill − RAG` intervals are descriptive.

## Results

Full per-model condition metrics, tool-use counts, paired differences and scenario-by-scenario tables (all 24 held-out and 46 development scenarios) are in [Gemma 4 E2B](gemma-4-e2b.md), [Gemma 4 E4B](gemma-4-e4b.md), [Qwen3.5 4B](qwen35-4b.md) and [Qwen3.5 9B](qwen35-9b.md).

### 1. Held-out repair effectiveness (RQ1)

![Official held-out macro repair score by model and adaptation method](figures/fig1_heldout_macro_scores.png)

_Figure 1. Official held-out macro score (mean over 24 scenarios, 5 repetitions per scenario = 120 attempts per bar) with 95% percentile bootstrap intervals over scenarios. Stars mark the highest-scoring condition within each model; the right panel shows the four-model mean._

#### Held-out macro score by model and four-model summary (24 scenarios × 5 repeats)

| Condition   | Gemma 4 E2B | Gemma 4 E4B | Qwen3.5 4B | Qwen3.5 9B | **4-Model Macro [95% CI]** | **Full repair [95% CI]** | **5/5 · 1–4/5 · 0/5** | Turns | Tokens | Direct cost |
| ----------- | ----------: | ----------: | ---------: | ---------: | -------------------------- | ------------------------ | --------------------: | ----: | -----: | ----------: |
| baseline    |       0.311 |       0.536 |      0.772 |      0.894 | 0.628 [0.562, 0.690]       | 50.6% [41.7, 59.2]       |          23 · 47 · 26 |  18.6 | 141.8K |       $1.59 |
| skill       |       0.453 |       0.589 |      0.775 |      0.906 | 0.681 [0.590, 0.767]       | 56.5% [45.0, 67.3]       |          30 · 45 · 21 |  24.8 | 274.2K |       $2.21 |
| prompt      |       0.458 |       0.650 |      0.767 |  **0.939** | 0.703 [0.629, 0.774]       | 59.8% [50.4, 68.8]       |          33 · 47 · 16 |  22.2 | 167.8K |       $1.67 |
| harness     |   **0.524** |       0.678 |      0.756 |      0.883 | 0.710 [0.618, 0.794]       | 61.0% [49.0, 71.9]       |          32 · 47 · 17 |  27.3 | 324.0K |       $2.26 |
| fine-tuning |       0.483 |       0.689 |      0.767 |      0.914 | 0.713 [0.617, 0.797]       | 60.6% [49.2, 71.0]       |          31 · 47 · 18 |  34.0 | 325.0K |       $2.56 |
| **rag**     |       0.497 |   **0.728** |  **0.789** |      0.917 | **0.733 [0.646, 0.811]**   | **64.0% [53.1, 74.0]**   |      **35 · 44 · 17** |  22.7 | 200.1K |       $1.84 |

_Tokens are mean total processed tokens (prompt + completion) per attempt across the 480 attempts per condition; Direct cost sums the four models' RTX 3090 hourly wall costs._

![Paired per-scenario macro score differences on held-out](figures/fig2_paired_deltas_forest.png)

_Figure 2. Paired per-scenario macro differences on the 24 held-out scenarios. Horizontal bars show the four-model mean and 95% bootstrap interval; coloured markers show individual model point estimates._

#### Paired per-scenario differences vs pre-registered predictions (Held-out, 95% bootstrap intervals)

| Comparison                  | Gemma 4 E2B                   | Gemma 4 E4B                   | Qwen3.5 4B              | Qwen3.5 9B                  | **4-Model Mean [95% CI]**   | Pre-registered | Verdict (Mean)            |
| --------------------------- | ----------------------------- | ----------------------------- | ----------------------- | --------------------------- | --------------------------- | -------------- | ------------------------- |
| **Prompt − baseline**       | **+0.147 [+0.044, +0.261]**   | **+0.114 [+0.017, +0.200]**   | −0.006 [−0.081, +0.064] | **+0.044 [+0.003, +0.092]** | **+0.075 [+0.035, +0.115]** | Clear gain     | Supported                 |
| **Skill − baseline**        | **+0.142 [+0.042, +0.253]**   | +0.053 [−0.067, +0.169]       | +0.003 [−0.075, +0.081] | +0.011 [−0.033, +0.061]     | **+0.052 [+0.001, +0.103]** | Clear gain     | Supported                 |
| **RAG − baseline**          | **+0.186 [+0.075, +0.306]**   | **+0.192 [+0.100, +0.286]**   | +0.017 [−0.072, +0.097] | +0.022 [−0.008, +0.056]     | **+0.104 [+0.063, +0.145]** | Clear gain     | Supported                 |
| **Harness − baseline**      | **+0.212 [+0.110, +0.325]**   | **+0.142 [+0.039, +0.253]**\* | −0.017 [−0.125, +0.075] | −0.011 [−0.067, +0.042]     | **+0.082 [+0.025, +0.136]** | Clear gain     | Supported                 |
| **Fine-tuning − baseline**  | **+0.172 [+0.067, +0.286]**\* | **+0.153 [+0.039, +0.264]**\* | −0.006 [−0.072, +0.053] | +0.019 [−0.003, +0.044]     | **+0.085 [+0.033, +0.137]** | Clear gain     | Supported                 |
| **Skill − prompt**          | −0.006 [−0.075, +0.064]       | −0.061 [−0.136, +0.017]       | +0.008 [−0.061, +0.078] | **−0.033 [−0.067, −0.006]** | −0.023 [−0.058, +0.011]     | Little change  | Unresolved (expected)     |
| **RAG − prompt**            | +0.039 [−0.011, +0.092]       | **+0.078 [+0.006, +0.153]**   | +0.022 [−0.039, +0.081] | −0.022 [−0.061, +0.014]     | **+0.029 [+0.001, +0.058]** | Little change  | Contradicted (positive)   |
| **Harness − skill**         | **+0.071 [+0.024, +0.121]**   | **+0.089 [+0.008, +0.178]**   | −0.019 [−0.075, +0.028] | −0.022 [−0.067, +0.019]     | +0.030 [−0.005, +0.063]     | Small gain     | Unresolved                |
| **Harness − RAG**           | +0.026 [−0.056, +0.107]       | −0.050 [−0.144, +0.042]       | −0.033 [−0.089, +0.017] | −0.033 [−0.072, +0.003]     | −0.023 [−0.059, +0.010]     | Small gain     | Unresolved                |
| **Fine-tuning − prompt**    | +0.025 [−0.078, +0.122]       | +0.039 [−0.061, +0.133]       | +0.000 [−0.058, +0.061] | −0.025 [−0.072, +0.014]     | +0.010 [−0.035, +0.056]     | Clear gain     | Unresolved                |
| _Skill − RAG (descriptive)_ | −0.044 [−0.106, +0.014]       | **−0.139 [−0.239, −0.039]**   | −0.014 [−0.061, +0.036] | −0.011 [−0.044, +0.022]     | **−0.052 [−0.085, −0.017]** | Open           | Descriptive (RAG > Skill) |

_\*Pre-registered as `Strong gain (separated)`; all three are **Partially supported (paired only)** because paired intervals exclude zero while single-condition intervals overlap across scenario difficulty._

**Why the scores moved as they did.** Four mechanisms observed directly in the held-out transcripts explain the RQ1 pattern:

1. **Baseline stopping behaviour separates the two model families.** Under `baseline`, Gemma 4 E2B and E4B finish cleanly in 5.5 and 7.0 turns on average, producing 106/120 and 74/120 incomplete early stops and zero turn-limit endings. Adding the structured troubleshooting prompt (`prompt`) doubles turns to 10.1 and 11.9, cuts incomplete early stops to 85/120 and 56/120, and raises macro scores by +0.147 and +0.114. By contrast, Qwen3.5 4B already runs 36.4 turns under `baseline` (40/120 turn-limit endings, only 9/120 incomplete early stops). Adding the verification prompt pushes Qwen3.5 4B further into the turn cap (62/120 turn-limit endings, 27 of which already achieved score 1.0 before running out of turns while re-verifying), leaving `Prompt − baseline` flat (−0.006). Qwen3.5 9B has enough turn headroom (25.4 turns, 14/120 turn limits) that `prompt` trims incomplete early stops from 8/120 to 3/120 and lifts macro score to 0.939 (+0.044).
2. **Skills are invoked indiscriminately and displace context and turns.** Across held-out attempts, `skill` called `load_skill` in 92%–99% of attempts and `load_reference` in 38%–71%, expanding processed tokens to 1.44×–1.90× `prompt`. Unlike `rag` (which adds one paragraph to `prompt`), `skill` uses a separate system prompt written during skill development. On Gemma 4 E4B this increased incomplete early stops from 56/120 (`prompt`) to 63/120 (`skill`), with steep drops on `init-container-order` (0.60 → 0.20) and `pdb-min-available` (1.00 → 0.60). On Qwen3.5 9B the extra skill turns raised turn-limit endings from 12/120 to 19/120 and lowered macro score by −0.033 (−0.067 to −0.006).
3. **RAG adds knowledge selectively, though Gemma 4 E4B's gain is not purely from retrieved passages.** In `rag`, models called `search_docs` in 66% of attempts on E2B (79/120), 78% on Qwen 4B (94/120) and 77% on Qwen 9B (92/120), but in only 30% of attempts on Gemma 4 E4B (36/120, 37 calls). On E4B's largest held-out gains over `prompt` — `node-cordoned` (0.20 → 0.73), `job-active-deadline` (0.53 → 0.87), `init-container-order` (0.60 → 0.93) and `pv-released-claimref` (0.13 → 0.53) — `search_docs` was invoked in 2/5, 3/5, 2/5 and 0/5 attempts respectively. E4B's +0.078 held-out `RAG − prompt` margin therefore reflects retrieved documentation where used together with search-prompt framing and five-run stochastic variance, whereas the four-model empty-index control ([generalization-and-controls.md](generalization-and-controls.md)) isolates a consistent positive retrieval lift across all four models.
4. **The Harness completion check rescues early stoppers but starves persistent models of turns.** Because `harness` inherits `skill`'s prompt and skill-loading overhead (`load_skill` in 82%–100% of attempts) while halving `search_docs` use (18%–33%), its net effect depends on whether the model reaches the completion check before turn 50:
   - On Gemma 4 E2B (0/120 turn limits), the check fired in 78/120 attempts and 21 reached full repair, lifting E2B from 0.453 (`skill`) to 0.524 (`harness`, +0.071, highest condition on E2B).
   - On Gemma 4 E4B (0/120 turn limits), the check fired in 69/120 attempts and 35 reached full repair, recovering +0.089 over `skill` (0.589 → 0.678), yet still trailing `rag` (0.728) because of `skill`'s overhead.
   - On Qwen3.5 4B, `harness` hit the 50-turn limit in 67/120 attempts (55.8%), so the check fired in only 16/120 attempts (14/16 succeeded when reached).
   - On Qwen3.5 9B, `harness` more than doubled turn-limit endings relative to `prompt` (26/120 vs 12/120; check fired in 26/120 with 24/26 full repairs), dropping score to 0.883 — below `baseline` (0.894).

**Evaluation of the original hypothesis.** Under the pre-registered decision rules ([final-predictions/README.md](../final-predictions/README.md)), the original thesis order `baseline < prompt < {skill, RAG} < harness` is supported for `baseline < prompt` and `prompt < RAG`, not supported for `prompt < skill` (−0.023), and not supported for `{skill, RAG} < harness` (which requires both `Harness − skill` and `Harness − RAG` wholly above zero). All direct paired difference-of-differences 95% intervals for the pre-registered ★ ranking claims cross zero on 24 scenarios ([generalization-and-controls.md](generalization-and-controls.md)).

### 2. Complete repairs (RQ2), repeatability (RQ3) and termination behaviour

![RQ3 repeatability and cross-family LoRA turn-limit rates](figures/fig6_rq2_rq3_consistency_and_terminations.png)

_Figure 3. Panel A shows repeatability across the 96 `model × scenario` held-out pairs per condition (`5/5` solved on all attempts, `1–4/5` inconsistent, `0/5` never solved). Panel B shows the share of held-out attempts hitting the 50-turn limit under base `prompt` vs Qwen3.5 9B-teacher LoRA `fine-tuning`._

- **Complete vs partial repairs (RQ2).** Full-repair rates mirror macro scores and convert partial recovery into verified restoration rather than inflating partial credit. Across 480 attempts per method, full repairs rise from 50.6% (`baseline`, 243/480) to 56.5% (`skill`, +5.8 pp [−1.0, +12.3]), 59.8% (`prompt`, +9.2 pp [+4.4, +13.8]), 60.6% (`fine-tuning`, +10.0 pp [+4.2, +15.6]), 61.0% (`harness`, +10.4 pp [+2.5, +17.7]) and 64.0% (`rag`, 307/480, +13.3 pp [+7.7, +18.8]), while partial repairs (`0 < score < 1`) drop from 33.8% (162/480) to 24.4% (117/480). `rag` is wholly above `prompt` (+4.2 pp [+0.6, +7.9]) and `skill` (+7.5 pp [+2.7, +12.3]) on full-repair rate. The pre-registered RQ2 prediction that fine-tuning would raise full-repair rate over `prompt` on Gemma E2B and E4B is unresolved (−0.8 pp [−10.8, +8.3] on E2B; +6.7 pp [−3.3, +16.7] on E4B).
- **Repeatability (RQ3).** Pairs solved on all five attempts (`5/5`) rise from 23/96 (`baseline`) to 30/96 (`skill`), 31/96 (`fine-tuning`), 32/96 (`harness`), 33/96 (`prompt`) and 35/96 (`rag`). Almost half of all model-scenario pairs (44–47/96) remain in the inconsistent `1–4/5` band under every method. Qwen3.5 9B `prompt` reaches 19/24 `5/5` solves (zero `0/5` failures), while Gemma 4 E4B `rag` doubles consistent solves over `prompt` (7/24 vs 3/24).
- **Hardest and easiest held-out faults.** Across all 24 runs (120 attempts per scenario), the hardest faults were `secret-file-volume` (mean 0.27; Qwen 9B averaged 0.30), `secret-double-encoded` (0.30; E2B 0.02 vs Qwen 9B 0.80), `resourcequota-create` (0.34) and `pv-released-claimref` (0.45). The easiest were `service-selector-mismatch` (0.97), `deployment-paused-rollout` (0.92), `serviceaccount-missing` (0.91) and `image-pull-never` (0.88).
- **Why Gemma 4 E2B fine-tuning appeared stronger in validation (+0.247) than on held-out (+0.025).** E2B fine-tuning's absolute score was unchanged between studies: 0.479 on the 8 validation scenarios ([fine-tuning/README.md](../fine-tuning/README.md)), 0.483 on the 24 held-out scenarios, and 0.522 on the 46 development scenarios. Two factors compressed the delta on held-out: (1) base `prompt` scored nearly twice as high on held-out (0.458) as on the 8 validation scenarios (0.233, where 4 scenarios caused 39/48 early stops), and (2) the adapter's learned persistence behaved bimodally on held-out. When E2B `fine-tuning` finished cleanly (46/120 attempts), it averaged 0.797 (30/46 full), rescuing 10 scenarios where base `prompt` stopped early (e.g., `pv-released-claimref` 0.00 → 0.53, `job-active-deadline` 0.27 → 0.60). On the other 71/120 attempts (59.2%), it hit the 50-turn limit with mean score 0.291 (only 4/71 solved; 92% of the last 15 commands were distinct and 80% included cluster mutations, indicating undirected exploration rather than a frozen syntax loop), regressing 8 scenarios that base `prompt` already solved (`pvc-dynamic-mount` 0.60 → 0.00, `deployment-paused-rollout` 1.00 → 0.60).

### 3. Cost, token efficiency and GPU throughput (RQ4)

![RQ4 efficiency frontier: held-out macro score vs processed tokens](figures/fig4_efficiency_frontier.png)

_Figure 4. Held-out macro score versus mean total processed tokens per attempt (log scale). Dashed lines trace each model's accuracy-token Pareto frontier._

- **Efficiency frontier.** Across all four models, `prompt` (167.8K avg tokens, $1.67 total held-out GPU cost) and `rag` (200.1K tokens, $1.84) dominate `skill` (274.2K tokens, $2.21) and `harness` (324.0K tokens, $2.26). Only on Gemma 4 E2B does `harness` extend the frontier past `rag` (+0.026 macro at 2.23× `rag`'s tokens). On Gemma 4 E4B, `rag` adds +0.078 over `prompt` for +6.4K tokens/attempt and identical GPU cost ($0.23).
- **Pre-registered RQ4 cost predictions.**
  - _Higher processed tokens for fine-tuned Gemma vs `prompt`:_ **Supported** on both models — E2B +387.3K (+318.1K to +455.5K; 10.6× `prompt`, $0.42 vs $0.15) and E4B +297.0K (+232.9K to +362.8K; 6.5× `prompt`, $0.70 vs $0.23).
  - _Fewer tool calls for fine-tuned Qwen vs `prompt`:_ **Supported** on Qwen3.5 4B (−6.8 calls, −8.9 to −4.6; −56.1K tokens, −93.5K to −13.6K; turn-limit rate drops from 51.7% to 30.0%) and **unresolved** in the same direction on Qwen3.5 9B (−1.4 calls, −2.8 to +0.1; +0.8K tokens).
- **Training cost and RTX 3090 throughput.** Training the four Qwen3.5 9B-teacher LoRA adapters on Modal A100 GPUs cost $12.60 (half of the $25.19 two-teacher study in [fine-tuning/README.md](../fine-tuning/README.md)), excluding teacher trajectory collection; `prompt`, `skill`, `rag` and `harness` incurred $0 training cost. On RTX 3090, LoRA serving reduced per-slot decode speed by 13%–23% on Qwen3.5 and up to 50%–60% on Gemma 4 while preserving MTP draft acceptance within 1–2 percentage points (full throughput and cost tables in [evidence.md](evidence.md)).

### 4. Generalization, empty-index control and statistical power

Full tables and plots for these diagnostic checks are in [generalization-and-controls.md](generalization-and-controls.md).

- **Generalization gap.** Baseline difficulty matches between corpora (0.606 development vs 0.628 held-out). `prompt` (+0.081 vs +0.075) and `rag` (+0.101 vs +0.104) transfer without shrinkage, whereas `skill` (−53%), `harness` (−37%) and `fine-tuning` (−48%) drop sharply on unseen faults, inverting the top-ranked method relative to the development set (`fine-tuning` 0.769 on development vs `rag` 0.733 on held-out). Within the final development run, Gemma fine-tuning gains exclusively on the 38 trained-on scenarios (+0.257 E2B, +0.127 E4B over `prompt`) and scores below `prompt` on the 8 excluded validation scenarios (−0.146 on both).
- **Empty-index RAG control.** Exposing `search_docs` backed by an empty index slightly lowers development scores on three of four models (`Empty − Prompt` mean −0.018), while restoring the Kubernetes 1.37 corpus raises scores on all four models (`RAG − Empty` mean +0.038; +0.062 E2B, +0.013 E4B, +0.070 Qwen 4B, +0.009 Qwen 9B; intervals cross zero at 1 repetition).
- **Variance decomposition (`R = 5` vs `R → ∞`).** Six of the ten primary comparisons (plus descriptive `Skill − RAG`) are resolved at `R = 5`. `Fine-tuning − prompt` (+0.010) is irreducibly heterogeneous across the 24 scenarios (`R → ∞` normal 95% floor [−0.022, +0.042], 47% between-scenario variance). The remaining three unresolved pairs (`Harness − skill` +0.030, `Skill − prompt` −0.023, `Harness − RAG` −0.023) would require an estimated 7 to 16 repetitions to resolve without changing the practical ranking.

## Conclusions

1. **On-demand documentation retrieval (`rag`) is the strongest overall adaptation on unseen Kubernetes faults.** It achieves the highest held-out macro score (0.733), full-repair rate (64.0%) and 5/5 consistency (35/96), is the only method statistically above `prompt` (+0.029), outperforms `skill` on all four models (+0.052) at 23%–40% lower token cost, generalizes with zero shrinkage from development to held-out, and requires no training.
2. **Adaptation effectiveness depends on the base model's dominant failure mode.** For weaker models that stop before verifying repairs (Gemma 4 E2B, E4B), structured prompts, retrieval and completion checks yield +0.11 to +0.21 gains. For models that already persist to the turn limit (Qwen3.5 4B) or operate near ceiling (Qwen3.5 9B), heavy skill and harness scaffolding consumes turns and context without improving — and on Qwen3.5 9B degrades — repair accuracy.
3. **Development-set evaluation overstates tuned and trained methods.** Skills, the Harness and LoRA fine-tuning all lost 37%–53% of their gain over `baseline` when moved to disjoint held-out faults, reversing the top-ranked method relative to the development benchmark. This confirms the methodological necessity of a strictly frozen held-out fault set.
4. **Cross-family trajectory distillation transfers persistence without stopping judgement.** Training Gemma on Qwen3.5 9B trajectories removed early stops but pushed 34%–59% of held-out attempts to the 50-turn limit at 6.5×–10.6× `prompt`'s token cost. Same-family distillation on Qwen3.5 4B avoided token bloat (−15% tokens, −6.8 calls) but did not improve held-out accuracy.

## Limitations

- **Single domain and cluster scale.** All 70 scenarios test single-node `kind` clusters on Kubernetes 1.37; transfer to multi-node production clusters, concurrent failures or non-Kubernetes systems is untested.
- **Unequal development tuning effort.** As noted in [research-design.md](../../research-design.md), `skill` underwent 11 development iterations, `rag` 6 and `prompt` 3; `rag` outperformed `skill` despite fewer iterations.
- **Fixed 4-bit quantization.** Models ran at pinned 4-bit GGUF quantization (`UD-Q4_K_XL` QAT for Gemma 4, `Q4_K_M` for Qwen3.5) reflecting consumer 8–24 GB VRAM constraints; sensitivity to quantization precision is left to follow-up work.
- **Single-repeat empty-index control on development only.** The `empty-rag` control ran once per model on the 46 development scenarios rather than five times on held-out, leaving wide per-model intervals despite consistent positive retrieval lift across all four models; additionally, Gemma 4 E4B queried `search_docs` in only 30% of held-out `rag` attempts (36/120), so its held-out `RAG − prompt` margin cannot be attributed exclusively to retrieved passages.
- **Targeted retries of infrastructure errors.** Three `qwen35-4b` runs (15 attempts total across held-out `rag`, dev `skill` and dev `empty-rag`) merged clean retries of attempts lost to transient Vast.ai network timeouts; no valid attempts were discarded or repeated.

## Sub-documents and evidence

- Per-model details and scenario tables: [Gemma 4 E2B](gemma-4-e2b.md), [Gemma 4 E4B](gemma-4-e4b.md), [Qwen3.5 4B](qwen35-4b.md), [Qwen3.5 9B](qwen35-9b.md)
- Diagnostic controls, ★ difference-of-differences tests and variance audit: [generalization-and-controls.md](generalization-and-controls.md)
- RTX 3090 throughput, recovery log, scripts and complete 52-run manifest: [evidence.md](evidence.md)
- Verified raw run artifacts (52 runs, 4,168 attempts): [raw/](raw/)
