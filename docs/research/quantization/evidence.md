# Evidence, pinned profiles and token accounting

## 1. Pinned quantization profiles and GGUF artifacts

Every checkpoint is pinned by HuggingFace repository, commit revision, filename and SHA-256 digest under `benchmark/model-profiles/<profile>.env` with vendor sampling presets in `inference/models-preset.ini`. The four Q4 anchor runs (`source = anchor`) are reused directly from `docs/research/final-evaluation/raw/held-out/<model>/prompt/`.

| Profile              | Source | Repository                        | GGUF file                            | Size (GiB) | Build    | SHA-256 (first 12) |
| -------------------- | ------ | --------------------------------- | ------------------------------------ | ---------: | -------- | ------------------ |
| `gemma-4-e2b-qat-q2` | New    | `unsloth/gemma-4-E2B-it-qat-GGUF` | `gemma-4-E2B-it-qat-UD-Q2_K_XL.gguf` |      2.036 | `b13741` | `0a5bbc20f91f`     |
| `gemma-4-e2b`        | Anchor | `unsloth/gemma-4-E2B-it-qat-GGUF` | `gemma-4-E2B-it-qat-UD-Q4_K_XL.gguf` |      2.440 | `b10964` | `e531007218df`     |
| `gemma-4-e2b-q8`     | New    | `unsloth/gemma-4-E2B-it-GGUF`     | `gemma-4-E2B-it-Q8_0.gguf`           |      4.702 | `b10964` | `605d3c2647d7`     |
| `gemma-4-e4b-qat-q2` | New    | `unsloth/gemma-4-E4B-it-qat-GGUF` | `gemma-4-E4B-it-qat-UD-Q2_K_XL.gguf` |      2.998 | `b13741` | `79dde517866c`     |
| `gemma-4-e4b-ptq-q2` | New    | `unsloth/gemma-4-E4B-it-GGUF`     | `gemma-4-E4B-it-UD-Q2_K_XL.gguf`     |      3.499 | `b10964` | `cc92186419be`     |
| `gemma-4-e4b`        | Anchor | `unsloth/gemma-4-E4B-it-qat-GGUF` | `gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf` |      3.926 | `b10964` | `df0fd4ee0707`     |
| `gemma-4-e4b-ptq-q4` | New    | `unsloth/gemma-4-E4B-it-GGUF`     | `gemma-4-E4B-it-UD-Q4_K_XL.gguf`     |      4.774 | `b10964` | `3cf61de12daa`     |
| `gemma-4-e4b-q8`     | New    | `unsloth/gemma-4-E4B-it-GGUF`     | `gemma-4-E4B-it-Q8_0.gguf`           |      7.630 | `b10964` | `f8854aa4480d`     |
| `qwen35-4b-q2`       | New    | `unsloth/Qwen3.5-4B-MTP-GGUF`     | `Qwen3.5-4B-UD-Q2_K_XL.gguf`         |      1.976 | `b10964` | `8731639bc713`     |
| `qwen35-4b`          | Anchor | `unsloth/Qwen3.5-4B-MTP-GGUF`     | `Qwen3.5-4B-Q4_K_M.gguf`             |      2.640 | `b10964` | `3874209241c9`     |
| `qwen35-4b-q8`       | New    | `unsloth/Qwen3.5-4B-MTP-GGUF`     | `Qwen3.5-4B-Q8_0.gguf`               |      4.294 | `b10964` | `4f40ff26e3b6`     |
| `qwen35-9b-q2`       | New    | `unsloth/Qwen3.5-9B-MTP-GGUF`     | `Qwen3.5-9B-UD-Q2_K_XL.gguf`         |      4.136 | `b10964` | `1a7218bf3674`     |
| `qwen35-9b-q3`       | New    | `unsloth/Qwen3.5-9B-MTP-GGUF`     | `Qwen3.5-9B-Q3_K_M.gguf`             |      4.503 | `b10964` | `b29f4ce42573`     |
| `qwen35-9b`          | Anchor | `unsloth/Qwen3.5-9B-MTP-GGUF`     | `Qwen3.5-9B-Q4_K_M.gguf`             |      5.466 | `b10964` | `e8dd94817e95`     |
| `qwen35-9b-q8`       | New    | `unsloth/Qwen3.5-9B-MTP-GGUF`     | `Qwen3.5-9B-Q8_0.gguf`               |      9.114 | `b10964` | `107125cda29d`     |

_(Exact full SHA-256 digests and pinned commit hashes are recorded in [analysis_summary.json](analysis_summary.json) and `benchmark/model-profiles/*.env`.)_

## 2. Data integrity

- **Zero infrastructure errors across all 1,800 attempts (`1,320` new + `480` anchor).** One initial `qwen35-4b-q8` run experienced a host GPU PCIe drop (`CUDA unspecified launch failure`) mid-run and was cancelled and re-executed cleanly from scratch on a healthy RTX 3090 (`120/120` clean attempts).
- **One genuine agent wall-clock timeout.** On `qwen35-4b-q2`, `pvc-dynamic-mount` attempt 2 reached the 1,800 s attempt limit at turn 50 during active inference and is retained as a failed attempt (`score = 0`).

## 3. Per-run token accounting

Across the 11 new quantization runs (`1,320` attempts), inference processed **217.57M total tokens**: `211.42M` prompt tokens (`204.78M` KV-cache hits = **96.9%** hit rate, `6.63M` newly prefilled) and `6.15M` generated tokens (`3.34M` of `5.84M` MTP draft tokens accepted = **57.3%**), consuming `2.37` prefill slot-hours and `46.57` decode slot-hours. Including the 4 reused Q4 anchors (`15` checkpoints, `1,800` attempts), the full quantization matrix totals **298.10M tokens** (`96.7%` KV-cache hit, `57.2%` MTP acceptance).

| Profile              | Source | Attempts | Total tokens | Prompt tokens | KV-cache hit | New prefill | Generated | MTP acc. |
| -------------------- | ------ | -------: | -----------: | ------------: | -----------: | ----------: | --------: | -------: |
| `gemma-4-e2b-qat-q2` | New    |  120/120 |        0.20M |         0.08M |        92.2% |       0.01M |     0.12M |    26.9% |
| `gemma-4-e2b`        | Anchor |  120/120 |        4.83M |         4.39M |        92.0% |       0.35M |     0.44M |    41.8% |
| `gemma-4-e2b-q8`     | New    |  120/120 |        3.99M |         3.66M |        92.2% |       0.29M |     0.34M |    40.3% |
| `gemma-4-e4b-qat-q2` | New    |  120/120 |        2.53M |         2.15M |        91.1% |       0.19M |     0.38M |    39.5% |
| `gemma-4-e4b-ptq-q2` | New    |  120/120 |        2.84M |         2.48M |        89.9% |       0.25M |     0.36M |    47.5% |
| `gemma-4-e4b`        | Anchor |  120/120 |        6.49M |         6.05M |        93.3% |       0.40M |     0.43M |    55.4% |
| `gemma-4-e4b-ptq-q4` | New    |  120/120 |        6.03M |         5.63M |        93.6% |       0.36M |     0.40M |    52.9% |
| `gemma-4-e4b-q8`     | New    |  120/120 |        5.10M |         4.75M |        92.7% |       0.34M |     0.36M |    53.6% |
| `qwen35-4b-q2`       | New    |  120/120 |       55.00M |        53.61M |        97.6% |       1.27M |     1.39M |    61.8% |
| `qwen35-4b`          | Anchor |  120/120 |       45.60M |        44.73M |        97.2% |       1.26M |     0.87M |    62.5% |
| `qwen35-4b-q8`       | New    |  120/120 |       40.86M |        40.04M |        97.2% |       1.10M |     0.81M |    65.0% |
| `qwen35-9b-q2`       | New    |  120/120 |       48.97M |        48.12M |        97.6% |       1.17M |     0.85M |    65.2% |
| `qwen35-9b-q3`       | New    |  120/120 |       29.79M |        29.19M |        96.9% |       0.91M |     0.61M |    68.2% |
| `qwen35-9b`          | Anchor |  120/120 |       23.61M |        23.05M |        96.1% |       0.89M |     0.57M |    68.3% |
| `qwen35-9b-q8`       | New    |  120/120 |       22.25M |        21.71M |        96.6% |       0.74M |     0.54M |    69.1% |

## 4. Cross-study benchmark token accounting (73 canonical runs)

Summing all three final-phase benchmark studies (zero overlapping runs counted twice):

| Study                                                                           |   Runs |  Attempts |  Total tokens | Prompt tokens | KV-cache hit | New prefill |  Generated |  MTP acc. |
| ------------------------------------------------------------------------------- | -----: | --------: | ------------: | ------------: | -----------: | ----------: | ---------: | --------: |
| [Final evaluation](../final-evaluation/README.md) — held-out (24 × 5)           |     24 |     2,880 |       687.83M |       672.66M |        96.3% |      24.62M |     15.17M |     56.0% |
| [Final evaluation](../final-evaluation/README.md) — development (46 × 1 + ctrl) |     28 |     1,288 |       280.95M |       274.80M |        96.1% |      10.72M |      6.16M |     56.1% |
| [Diagnostic controls](../final-evaluation-diagnostics/README.md)                |     10 |     1,200 |       419.83M |       412.11M |        97.1% |      11.76M |      7.72M |     54.0% |
| Quantization sweep (new runs)                                                   |     11 |     1,320 |       217.57M |       211.42M |        96.9% |       6.63M |      6.15M |     57.3% |
| **Grand total (all canonical runs)**                                            | **73** | **6,688** | **1,606.18M** | **1,570.99M** |    **96.6%** |  **53.73M** | **35.20M** | **55.7%** |

## 5. Raw data layout and regeneration

Raw artifacts for all 11 new runs (`results.json`, `run.json`, `server-vast.json` and 120 attempt JSON transcripts each) are stored under `docs/research/quantization/raw/<profile>/`, and the controlled 1-slot RTX 3090 throughput and VRAM sweep across all 15 checkpoints is stored in [raw/speed-sweep-rtx3090-b13741.json](raw/speed-sweep-rtx3090-b13741.json). All statistics, JSON summaries and figures regenerate deterministically from repository root:

```bash
python3 docs/research/quantization/full_analysis.py
uv run --with matplotlib --with numpy python3 docs/research/quantization/generate_figures.py
```
