# Evidence and reproducibility

## Configuration overlays

All three controls ran on the frozen 24 held-out scenarios (`benchmark/configs/held-out.yaml`, 5 repetitions per scenario = 120 attempts per run) on Vast.ai RTX 3090 (24 GB VRAM) instances serving `llama.cpp` CUDA `b10964` with multi-token prediction (`--spec-type draft-mtp`), identical to the [final evaluation](../final-evaluation/README.md). Each control isolated a single configuration file:

- [configs/empty-rag.yaml](configs/empty-rag.yaml): `agent: rag` with `retrieval.empty: true` (returns zero documents on `search_docs`).
- [configs/rag-check.yaml](configs/rag-check.yaml): `agent: harness` with `agents.harness.skills: false` and `rag`'s system prompt (`search_docs` + `check_before_finishing`, no skills).
- [configs/turn-cap-100.yaml](configs/turn-cap-100.yaml): `agent: prompt` with `max_turns: 100` and `max_tool_calls: 200`.

## Data integrity and recovery note

- **Zero unrecovered infrastructure errors across 1,200 attempts.** In the initial `empty-rag` run for Qwen3.5 9B, 4 of 120 attempts (`image-pull-never` attempt 5, `priorityclass-missing` attempt 5, `rolebinding-subject-namespace` attempt 5, `service-selector-mismatch` attempt 5) aborted at turn 0 during cluster setup (`run verify clean command 1: run "docker": exit status 1`). Those 4 attempts were retried under identical configuration and model weights, all 4 passed (`4/4` full repair), and the recovered attempt files were merged into `raw/empty-rag/qwen35-9b/` alongside `server-vast-retry-4.json`.
- **Six genuine agent wall-clock timeouts.** Under `turn-cap-100`, 4 attempts of Gemma 4 E2B LoRA (at turns 63, 83, 84 and 99) and 2 attempts of Qwen3.5 4B `prompt` (at turns 93 and 98) hit the 1,800 s attempt deadline during active inference. All 6 are retained as failed attempts (`0` score on uncompleted repairs; `0.333` partial credit where one of three grading checks already passed) with zero retries.

## Run ledger and token accounting

Across all 10 diagnostic runs (1,200 attempts), inference processed **419.83M total tokens**: `412.11M` prompt tokens (`400.35M` KV-cache hits = **97.1%** cache hit rate, `11.76M` newly prefilled tokens) and `7.72M` generated output tokens (`4.29M` of `7.94M` MTP draft tokens accepted = **54.0%** draft acceptance), totaling `3.35` prefill slot-hours and `72.47` decode slot-hours.

| Control        | Model               | Attempts | Macro [95% CI]       |            Full | Mean turns | Total tokens | KV-cache hit | Decode t/s | MTP acc. |
| -------------- | ------------------- | -------: | -------------------- | --------------: | ---------: | -----------: | -----------: | ---------: | -------: |
| `empty-rag`    | Gemma 4 E2B         |  120/120 | 0.400 [0.283, 0.525] |  26/120 (21.7%) |       10.7 |        5.21M |        92.9% |       71.8 |    39.9% |
| `empty-rag`    | Gemma 4 E4B         |  120/120 | 0.689 [0.567, 0.800] |  68/120 (56.7%) |       12.1 |        6.60M |        93.7% |       43.6 |    54.6% |
| `empty-rag`    | Qwen3.5 4B          |  120/120 | 0.753 [0.636, 0.858] |  81/120 (67.5%) |       41.8 |       47.18M |        97.2% |       28.2 |    62.5% |
| `empty-rag`    | Qwen3.5 9B          |  120/120 | 0.928 [0.867, 0.975] | 106/120 (88.3%) |       30.0 |       29.28M |        96.4% |       24.3 |    67.6% |
| `rag-check`    | Gemma 4 E2B         |  120/120 | 0.481 [0.378, 0.583] |  38/120 (31.7%) |       14.0 |       10.72M |        92.9% |       55.3 |    40.7% |
| `rag-check`    | Gemma 4 E4B         |  120/120 | 0.736 [0.628, 0.831] |  76/120 (63.3%) |       15.5 |       12.00M |        94.1% |       33.4 |    54.6% |
| `rag-check`    | Qwen3.5 4B          |  120/120 | 0.828 [0.742, 0.906] |  91/120 (75.8%) |       42.3 |       55.03M |        96.7% |       27.9 |    62.8% |
| `rag-check`    | Qwen3.5 9B          |  120/120 | 0.933 [0.856, 0.997] | 107/120 (89.2%) |       30.9 |       34.85M |        95.5% |       23.0 |    67.2% |
| `turn-cap-100` | Gemma 4 E2B (LoRA)  |  120/120 | 0.550 [0.444, 0.661] |  47/120 (39.2%) |       66.9 |      141.53M |        98.4% |       25.6 |    43.1% |
| `turn-cap-100` | Qwen3.5 4B (Prompt) |  120/120 | 0.869 [0.772, 0.947] |  97/120 (80.8%) |       50.4 |       77.42M |        97.8% |       26.9 |    64.5% |

## Raw data layout and regeneration

Raw artifacts for all 10 runs (`results.json`, `run.json`, `server-vast.json` and 120 per-attempt JSON transcripts each) are stored under `docs/research/final-evaluation-diagnostics/raw/<control>/<model>/`. All statistics, JSON summaries and figures regenerate deterministically from repository root:

```bash
python3 docs/research/final-evaluation-diagnostics/full_analysis.py
python3 docs/research/final-evaluation-diagnostics/generate_figures.py
```
