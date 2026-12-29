# Final evaluation diagnostic controls

## Summary

This study tests three post-hoc diagnostic controls on the frozen 24-scenario held-out Kubernetes repair benchmark (5 repetitions per scenario, 120 attempts per run, 10 runs = 1,200 attempts in total, zero unrecovered infrastructure errors) to resolve the three open mechanistic questions left by the [final evaluation](../final-evaluation/README.md):

- **Control A — Held-out empty-index RAG (`empty-rag`, 4 models): retrieved documentation drives the held-out `rag` gain.** On the four-model mean, exposing the `search_docs` tool and prompt backed by an empty index slightly lowers repair accuracy relative to `prompt` (`−0.011 [−0.038, +0.019]`, macro `0.692` vs `0.703`), whereas populating the Kubernetes 1.37 index produces a statistically resolved pure retrieval lift (`RAG − Empty-RAG = +0.040 [+0.011, +0.069]`, macro `0.733`). Gemma 4 E2B shows a resolved single-model retrieval gain (`+0.097 [+0.028, +0.178]`), while Gemma 4 E4B splits its `+0.078` `RAG − Prompt` margin evenly between search-prompt framing (`+0.039`) and retrieved passages (`+0.039`).
- **Control B — Skill-free Harness (`rag-check`, 4 models): removing the skill layer (tools and skill-oriented prompt) from `harness` recovers performance and produces the highest-scoring held-out agent.** Replacing `harness`'s skill-loading tools and separate skill-oriented system prompt with `rag`'s concise prompt plus `check_before_finishing` raises the four-model held-out mean from `0.710` (`harness`) to **`0.744`** (`RAG+check − Harness = +0.034 [+0.001, +0.071]`) while cutting processed tokens by 21%–37%. The improvement over `harness` is individually resolved on all three larger models: Gemma 4 E4B (`+0.058 [+0.017, +0.100]`), Qwen3.5 4B (`+0.072 [+0.008, +0.144]`) and Qwen3.5 9B (`+0.050 [+0.017, +0.089]`). Against `baseline` (`+0.116 [+0.078, +0.153]`) and `prompt` (`+0.041 [+0.015, +0.069]`), `rag-check` edges above `rag` (`+0.012 [−0.018, +0.041]`).
- **Control C — Doubled turn and tool-call budget (`turn-cap-100`, 2 models): the 50-turn cap was a binding ceiling for persistent models.** Raising `max_turns` from 50 to 100 (`max_tool_calls` from 100 to 200) lifts Qwen3.5 4B `prompt` from `0.767` to **`0.869`** (`+0.103 [+0.047, +0.164]`) and full repair rate from `64.2%` to **`80.8%`** (`+16.7 pp [+8.3, +25.0]`, 35 attempts solved past turn 50, `5/5` consistent scenarios nearly doubling from 8 to 15)—exceeding every 50-turn Qwen3.5 4B adaptation. On LoRA fine-tuned Gemma 4 E2B, doubling the cap lifts macro score from `0.483` to **`0.550`** (`+0.067 [−0.017, +0.153]`) and full repair rate from `28.3%` to **`39.2%`** (`+10.8 pp [+2.5, +20.0]`, 16 attempts solved past turn 50), making fine-tuned E2B the highest-scoring E2B condition at 2.76× the token budget.

## Question

The [final evaluation](../final-evaluation/README.md) left three concrete causal ambiguities on the 24 held-out scenarios:

1. **Retrieval vs prompt framing (`empty-rag`).** In the final evaluation, `rag` was the only adaptation whose paired 95% interval exceeded `prompt` (`+0.029 [+0.001, +0.058]`), yet Gemma 4 E4B queried `search_docs` in only 30% of attempts. Does held-out `rag` gain from retrieved Kubernetes documentation or from the added search instruction?
2. **Skills vs completion check inside Harness (`rag-check`).** Full `harness` (`rag` + `skills` + `check_before_finishing`) trailed `rag` by `−0.023 [−0.059, +0.010]` on held-out while consuming 62% more tokens. Was the `skills` layer dragging `harness` down, or did `check_before_finishing` itself hurt on unseen faults?
3. **Turn-limit truncation (`turn-cap-100`).** Under the 50-turn budget, Qwen3.5 4B (`prompt`) and cross-family LoRA fine-tuned Gemma 4 E2B ended at the turn limit in 51.7% (62/120) and 60.0% (72/120, plus 2 attempt timeouts) of attempts respectively. Were those models looping unproductively, or were they genuinely progressing toward repairs truncated at turn 50?

## Method

All 10 runs reused the exact frozen 24 held-out Kubernetes 1.37 scenarios (5 repetitions = 120 attempts per run), vendor sampling, multi-token prediction (`--spec-type draft-mtp`), 65,536-token per-slot context, 60 s tool-call timeout, 1,800 s attempt timeout, and Vast.ai RTX 3090 (24 GB) serving `llama.cpp` CUDA `b10964` from the [final evaluation](../final-evaluation/README.md). Each control isolated a single configuration overlay:

- **`empty-rag`** ([configs/empty-rag.yaml](configs/empty-rag.yaml)): runs the `rag` agent with `retrieval.empty: true` across all four models (exposing the `search_docs` tool and RAG system prompt while returning zero documents).
- **`rag-check`** ([configs/rag-check.yaml](configs/rag-check.yaml)): runs `harness` with `agents.harness.skills: false` and `rag`'s concise system prompt across all four models, keeping `search_docs` and `check_before_finishing` while removing both the skill tools and `harness`'s separate skill-oriented prompt (a combined skill-prompt-and-tools ablation).
- **`turn-cap-100`** ([configs/turn-cap-100.yaml](configs/turn-cap-100.yaml)): raises `max_turns` from 50 to 100 and `max_tool_calls` from 100 to 200 on `gemma-4-e2b-lora-qwen35-9b-data` (`prompt`, identical to the `fine-tuning` condition) and `qwen35-4b` (`prompt`).

Paired per-scenario differences (`S = 24`) and single-condition 95% confidence intervals use 10,000 seeded percentile bootstrap resamples (`seed = 42`, [full_analysis.py](full_analysis.py)), directly paired against the frozen held-out runs in `docs/research/final-evaluation/raw/held-out/`. Four attempts of `empty-rag` on Qwen3.5 9B that failed at turn 0 due to a transient Docker verify-clean error were retried once and merged (details in [evidence.md](evidence.md)).

## Results

![Summary of key paired diagnostic contrasts](figures/fig4_paired_diagnostic_deltas.png)

_Figure 1. Paired per-scenario 95% bootstrap intervals (`S = 24`) across all three diagnostic controls. Green intervals exclude zero in the positive direction._

### 1. Control A — Held-out empty-index RAG

Detailed analysis and per-scenario tables are in [empty-rag.md](empty-rag.md).

![Control A: held-out empty-index RAG decomposition](figures/fig1_empty_rag_heldout.png)

_Figure 2. Held-out macro scores comparing `prompt` (no search tool), `empty-rag` (empty index) and full `rag` (Kubernetes 1.37 corpus), with paired retrieval-lift callouts (`RAG − Empty-RAG`)._

| Model            | Prompt | Empty-RAG | Full RAG | Prompt effect (`Empty − Prompt`) | Retrieval lift (`RAG − Empty`) | Total (`RAG − Prompt`)      |
| ---------------- | -----: | --------: | -------: | -------------------------------- | ------------------------------ | --------------------------- |
| Gemma 4 E2B      |  0.458 |     0.400 |    0.497 | −0.058 [−0.128, +0.008]          | **+0.097 [+0.028, +0.178]**    | +0.039 [−0.011, +0.092]     |
| Gemma 4 E4B      |  0.650 |     0.689 |    0.728 | +0.039 [−0.019, +0.094]          | +0.039 [−0.036, +0.119]        | **+0.078 [+0.006, +0.153]** |
| Qwen3.5 4B       |  0.767 |     0.753 |    0.789 | −0.014 [−0.064, +0.036]          | +0.036 [−0.014, +0.092]        | +0.022 [−0.039, +0.081]     |
| Qwen3.5 9B       |  0.939 |     0.928 |    0.917 | −0.011 [−0.044, +0.022]          | −0.011 [−0.044, +0.019]        | −0.022 [−0.061, +0.014]     |
| **4-Model Mean** |  0.703 |     0.692 |    0.733 | −0.011 [−0.038, +0.019]          | **+0.040 [+0.011, +0.069]**    | **+0.029 [+0.001, +0.058]** |

### 2. Control B — Skill-free Harness (`rag-check`)

Detailed analysis, stopping telemetry and per-scenario tables are in [rag-check.md](rag-check.md).

![Control B: skill-free Harness ablation](figures/fig2_rag_check_ablation.png)

_Figure 3. Held-out macro scores comparing `prompt`, `skill`, full `harness`, `rag` and skill-free `rag-check` (`RAG` + `check_before_finishing`), with paired `RAG+check − Harness` callouts._

| Model            | Prompt |   RAG | Harness | **RAG+check** | `RAG+check − Harness`       | `RAG+check − RAG`       | `RAG+check − Prompt`        | Tokens (Har → R+C) |
| ---------------- | -----: | ----: | ------: | ------------: | --------------------------- | ----------------------- | --------------------------- | -----------------: |
| Gemma 4 E2B      |  0.458 | 0.497 |   0.524 |         0.481 | −0.043 [−0.115, +0.025]     | −0.017 [−0.094, +0.058] | +0.022 [−0.053, +0.097]     |  118K → 89K (−24%) |
| Gemma 4 E4B      |  0.650 | 0.728 |   0.678 |     **0.736** | **+0.058 [+0.017, +0.100]** | +0.008 [−0.089, +0.103] | **+0.086 [+0.006, +0.172]** | 158K → 100K (−37%) |
| Qwen3.5 4B       |  0.767 | 0.789 |   0.756 |     **0.828** | **+0.072 [+0.008, +0.144]** | +0.039 [−0.006, +0.086] | **+0.061 [+0.003, +0.122]** | 580K → 459K (−21%) |
| Qwen3.5 9B       |  0.939 | 0.917 |   0.883 |     **0.933** | **+0.050 [+0.017, +0.089]** | +0.017 [−0.006, +0.044] | −0.006 [−0.033, +0.022]     | 440K → 290K (−34%) |
| **4-Model Mean** |  0.703 | 0.733 |   0.710 |     **0.744** | **+0.034 [+0.001, +0.071]** | +0.012 [−0.018, +0.041] | **+0.041 [+0.015, +0.069]** | 324K → 235K (−28%) |

### 3. Control C — Doubled turn and tool-call cap (`turn-cap-100`)

Detailed analysis, termination shifts and per-scenario tables are in [turn-cap-100.md](turn-cap-100.md).

![Control C: 50-turn vs 100-turn budget](figures/fig3_turn_cap_100.png)

_Figure 4. Panel A compares 50-turn `rag`, 50-turn same-condition and 100-turn same-condition macro scores. Panel B breaks down all 120 attempts by termination mode, highlighting repairs completed past turn 50._

| Model & Condition   | 50-turn Macro (Full) |   100-turn Macro (Full) | Paired Macro Δ              | Paired Full-Rate Δ         | Solved >50t | Turns (50t → 100t) | Tokens (50t → 100t) |
| ------------------- | -------------------: | ----------------------: | --------------------------- | -------------------------- | ----------: | -----------------: | ------------------: |
| Gemma 4 E2B (LoRA)  |  0.483 (34/120, 28%) | **0.550 (47/120, 39%)** | +0.067 [−0.017, +0.153]     | **+10.8 pp [+2.5, +20.0]** |          16 |        41.5 → 66.9 |       428K → 1,179K |
| Qwen3.5 4B (Prompt) |  0.767 (77/120, 64%) | **0.869 (97/120, 81%)** | **+0.103 [+0.047, +0.164]** | **+16.7 pp [+8.3, +25.0]** |          35 |        40.3 → 50.4 |         380K → 645K |

## Limitations

- **Post-hoc scope.** All three controls were designed after inspecting the held-out final evaluation to diagnose observed mechanisms; they complement rather than overwrite the pre-registered main comparisons.
- **Combined prompt-and-tools ablation in Control B.** Because full `harness` uses a separate skill-oriented system prompt whereas `rag` extends `prompt` by one paragraph, `rag-check` removes both the skill tools (`list_skills`/`load_skill`) and `harness`'s skill-oriented prompt simultaneously; the `+0.034` gain therefore measures dropping the complete skill layer (prompt + tools) rather than tools alone under a fixed `harness` prompt.
- **Selective coverage for Control C.** Doubling the turn cap was evaluated only on the two model–condition pairs with the highest 50-turn exhaustion rates (Gemma 4 E2B LoRA and Qwen3.5 4B `prompt`), not across all 24 held-out cells.
- **Attempt wall-clock ceiling.** Under `max_turns = 100`, 4 attempts of Gemma 4 E2B LoRA (at turns 63–99) and 2 attempts of Qwen3.5 4B `prompt` (at turns 93 and 98) hit the 1,800 s attempt timeout before reaching turn 100; all 6 are counted as failures in the reported scores.

## Supporting files

- [Control A: Held-out empty-index RAG](empty-rag.md) — per-model search usage, decomposition and 24-scenario table.
- [Control B: Skill-free Harness (`rag-check`)](rag-check.md) — stopping telemetry, token reductions and 24-scenario table.
- [Control C: Doubled turn cap (`turn-cap-100`)](turn-cap-100.md) — termination shifts, >50-turn rescues and 24-scenario table.
- [Evidence and reproducibility](evidence.md) — configuration overlays, data recovery note, token accounting and raw run ledger.
- [full_analysis.py](full_analysis.py), [generate_figures.py](generate_figures.py), [analysis_summary.json](analysis_summary.json) — reproducible statistics and figure scripts.
