# Quantization sweep on held-out Kubernetes repair

## Summary

This study evaluates 15 quantized checkpoints across all four local models (Gemma 4 E2B, Gemma 4 E4B, Qwen3.5 4B, Qwen3.5 9B) on the frozen 24-scenario held-out Kubernetes 1.37 repair benchmark under the `prompt` agent (5 repetitions per scenario, 120 attempts per checkpoint, 1,800 attempts in total: 11 new quantization runs = 1,320 attempts plus the 4 reused Q4 anchors from the [final evaluation](../final-evaluation/README.md), zero infrastructure errors):

- **4-bit quantization is the accuracy–memory knee on every model.** Across all four models, 4-bit checkpoints retain **91.3%–100.3%** of 8-bit (`Q8_0`) repair accuracy while cutting GGUF weight size by **37%–49%** (`38.5%–48.5%` across the four primary 4-bit checkpoints; `37.4%` for E4B `PTQ-Q4_K_XL`): Gemma 4 E2B `0.458` vs `0.486` (`94.3%`, `−0.028 [−0.131, +0.072]`), Gemma 4 E4B QAT-Q4 `0.650` vs `0.700` (`92.9%`, `−0.050 [−0.117, +0.014]`), Qwen3.5 4B `0.767` vs `0.801` (`95.7%`, `−0.035 [−0.097, +0.029]`) and Qwen3.5 9B `0.939` vs `0.936` (`100.3%`, `+0.003 [−0.033, +0.033]`). On the four-model mean, `Q4 − Q8_0 = −0.027 [−0.061, +0.006]` (`96.2%` retention), validating the 4-bit choice used throughout the main study.
- **2-bit quantization causes catastrophic agentic collapse on Gemma 4, whereas Qwen3.5 degrades gracefully.** Both Gemma 4 E2B QAT-Q2 (`0.194`, `0/120` full repairs; `119/120` attempts emit zero tool calls) and Gemma 4 E4B QAT-Q2 (`0.194`, `0/120` full) drop to the untouched partial-credit floor, and E4B PTQ-Q2 (`0.233`, `4/120` full) barely fares better. In contrast, Qwen3.5 4B Q2 (`0.486`, `42/120` full at `1.98 GiB`) matches Gemma 4 E2B Q8_0 (`0.486` at `4.70 GiB`) and Qwen3.5 9B Q2 (`0.678`, `68/120` full at `4.14 GiB`) edges above Gemma 4 E4B QAT-Q4 (`0.650`). On the four-model mean, `Q2 − Q4 = −0.315 [−0.381, −0.254]` (`53.1%` retention of `Q8_0`).
- **Iso-VRAM scaling favours 3-bit/4-bit larger models over 8-bit smaller models, but not 2-bit over 4-bit.** Within Qwen3.5, 4B at 4-bit (`0.767`, `2.64 GiB`) significantly outperforms 9B at 2-bit (`0.678`, `4.14 GiB`; `9B Q2 − 4B Q4 = −0.089 [−0.175, −0.008]`) using 36% less memory. Once precision reaches 3-bit, however, Qwen3.5 9B Q3_K_M (`0.853`, `4.50 GiB`) beats 4B Q4 by `+0.086 [+0.014, +0.158]`, edges above 4B Q8_0 (`0.801`, `4.29 GiB`, `+0.051 [−0.017, +0.122]`) at essentially equal weight memory, and beats Gemma 4 E4B Q8_0 (`0.700`, `7.63 GiB`) by `+0.153 [+0.081, +0.233]`. The accuracy–memory Pareto frontier is occupied entirely by Qwen3.5 checkpoints: `4B Q2 → 4B Q4 → 4B Q8 → 9B Q3 → 9B Q4`.
- **QAT vs PTQ on Gemma 4 E4B delivers footprint efficiency at 4-bit, not 2-bit rescue.** At 4-bit, QAT-Q4 (`0.650`, `3.93 GiB`) matches PTQ-Q4 (`0.639`, `4.77 GiB`; `+0.011 [−0.056, +0.078]`) while saving `0.85 GiB` (`17.8%`). At 2-bit, neither QAT nor PTQ prevents remediation collapse (`QAT − PTQ = −0.039 [−0.097, +0.000]`).
- **Throughput, VRAM, MTP and a ternary `TQ2_0` runtime cliff.** In a controlled single-slot RTX 3090 sweep (`llama.cpp` `b13741`, `--parallel 1`, `65,536` context), raw decode without MTP scales strictly monotonically with weight bit-width (`Q4` beats `Q8_0` by **+29% to +46%**). With MTP enabled, **4-bit is the fastest format overall** (`388.5 t/s` E2B, `283.3 t/s` E4B QAT, `294.4 t/s` Qwen 4B, `208.2 t/s` Qwen 9B—beating `Q8_0` by **+17% to +37%** and matching or beating 2-bit on every model) because 2-bit distortion reduces speculative draft agreement (`1.03×–1.38×` MTP speedup at 2-bit vs `1.39×–1.68×` at 4-bit). In live held-out runs, Gemma 4's external `Q8_0` drafter drops by `−15 pp` at 2-bit (`41.8% → 26.9%` E2B; `55.4% → 39.5%` E4B QAT) while Qwen3.5's co-quantized MTP head stays steady (`69.1% → 65.2%` on 9B). Finally, Unsloth's Gemma 4 QAT-Q2 GGUFs pack ternary `TQ2_0` tensors that silently fell back to CPU (`3.1 t/s`, `0%` GPU) on `b10964`, requiring `b13741` to restore GPU execution (`284–302 t/s` solo).

## Question

The main evaluation froze all four models at 4-bit (`UD-Q4_K_XL` QAT for Gemma 4; `Q4_K_M` for Qwen3.5). For local deployment under tight VRAM budgets, three practical questions remain:

1. **Quantization degradation:** How much held-out repair accuracy does 4-bit forfeit relative to 8-bit (`Q8_0`), and how sharply does agentic repair degrade at 3-bit and 2-bit?
2. **Iso-VRAM and QAT vs PTQ trade-offs:** For a fixed memory budget, is it better to run a smaller model at higher precision or a larger model at lower precision—and does quantization-aware training (QAT) outperform post-training quantization (PTQ) on Gemma 4 E4B?
3. **Inference speed and speculative decoding:** How do prefill speed, decode throughput and multi-token prediction (MTP) draft acceptance vary across quantization formats on a single 24 GB RTX 3090?

## Method

All 11 new quantization checkpoints were evaluated on the exact frozen 24 held-out Kubernetes 1.37 scenarios under the `prompt` agent (`5` repetitions = `120` attempts per run, 50-turn / 100-tool-call / 1,800 s attempt limits, 65,536-token context per slot, vendor sampling, `--spec-type draft-mtp`) on Vast.ai RTX 3090 (24 GB) GPUs, and paired directly against the 4 frozen Q4 `prompt` anchors from the [final evaluation](../final-evaluation/README.md). Nine of the 11 new runs executed on `llama.cpp` CUDA `b10964` (identical to the final evaluation); the two ternary `TQ2_0` checkpoints (`gemma-4-e2b-qat-q2`, `gemma-4-e4b-qat-q2`) executed on `llama.cpp` CUDA `b13741` after diagnosing silent CPU fallback on `b10964` (details in [throughput-and-mtp.md](throughput-and-mtp.md)). All confidence intervals use 10,000 seeded percentile bootstrap resamples over the `S = 24` scenarios (`seed = 42`, [full_analysis.py](full_analysis.py)).

## Results

![Quantization degradation across bit-widths](figures/fig1_quantization_degradation.png)

_Figure 1. Held-out macro score (Panel A) and full-repair rate (Panel B) with 95% bootstrap intervals across 2-bit, 3-bit, 4-bit and 8-bit checkpoints for all four models (solid = primary QAT/PTQ series; dashed = Gemma 4 E4B PTQ comparison)._

![Accuracy–memory Pareto frontier](figures/fig2_iso_vram_frontier.png)

_Figure 2. Held-out macro score versus GGUF file size (GiB) across all 15 checkpoints. The dashed envelope traces the Pareto-optimal accuracy–memory frontier (`Qwen 4B Q2 → 4B Q4 → 4B Q8 → 9B Q3 → 9B Q4`)._

### Overview of all 15 checkpoints

| Model       | Quantization  | GGUF (GiB) | VRAM (MTP on) | Macro [95% CI]       |     Full repair | Ret. vs Q8 | `5/5 · 1–4 · 0/5` | Decode (MTP off / on) | MTP speedup | Held-out MTP acc. |
| ----------- | ------------- | ---------: | ------------: | -------------------- | --------------: | ---------: | :---------------: | --------------------: | ----------: | ----------------: |
| Gemma 4 E2B | `QAT-Q2_K_XL` |       2.04 |     1,712 MiB | 0.194 [0.125, 0.264] |    0/120 (0.0%) |      40.0% |    0 · 0 · 24     |     293.3 / 301.8 t/s |       1.03× |             26.9% |
| Gemma 4 E2B | `QAT-Q4_K_XL` |       2.44 |     2,126 MiB | 0.458 [0.342, 0.578] |  35/120 (29.2%) |      94.3% |    3 · 10 · 11    |     278.8 / 388.5 t/s |       1.39× |             41.8% |
| Gemma 4 E2B | `Q8_0`        |       4.70 |     3,322 MiB | 0.486 [0.367, 0.603] |  40/120 (33.3%) |     100.0% |    2 · 13 · 9     |     199.2 / 309.9 t/s |       1.56× |             40.3% |
| Gemma 4 E4B | `QAT-Q2_K_XL` |       3.00 |     3,964 MiB | 0.194 [0.125, 0.264] |    0/120 (0.0%) |      27.8% |    0 · 0 · 24     |     175.4 / 284.1 t/s |       1.62× |             39.5% |
| Gemma 4 E4B | `PTQ-Q2_K_XL` |       3.50 |     3,656 MiB | 0.233 [0.167, 0.300] |    4/120 (3.3%) |      33.3% |    0 · 2 · 22     |     180.1 / 249.3 t/s |       1.38× |             47.5% |
| Gemma 4 E4B | `QAT-Q4_K_XL` |       3.93 |     4,090 MiB | 0.650 [0.536, 0.756] |  64/120 (53.3%) |      92.9% |    3 · 18 · 3     |     172.4 / 283.3 t/s |       1.64× |             55.4% |
| Gemma 4 E4B | `PTQ-Q4_K_XL` |       4.77 |     4,624 MiB | 0.639 [0.528, 0.747] |  63/120 (52.5%) |      91.3% |    6 · 14 · 4     |     151.8 / 254.3 t/s |       1.68× |             52.9% |
| Gemma 4 E4B | `Q8_0`        |       7.63 |     6,540 MiB | 0.700 [0.594, 0.800] |  68/120 (56.7%) |     100.0% |    5 · 14 · 5     |     118.0 / 207.5 t/s |       1.76× |             53.6% |
| Qwen3.5 4B  | `UD-Q2_K_XL`  |       1.98 |     4,834 MiB | 0.486 [0.358, 0.611] |  42/120 (35.0%) |      60.7% |    3 · 12 · 9     |     225.7 / 280.3 t/s |       1.24× |             61.8% |
| Qwen3.5 4B  | `Q4_K_M`      |       2.64 |     5,512 MiB | 0.767 [0.675, 0.853] |  77/120 (64.2%) |      95.7% |    8 · 14 · 2     |     198.5 / 294.4 t/s |       1.48× |             62.5% |
| Qwen3.5 4B  | `Q8_0`        |       4.29 |     7,204 MiB | 0.801 [0.690, 0.893] |  88/120 (73.3%) |     100.0% |    8 · 14 · 2     |     153.3 / 251.0 t/s |       1.64× |             65.0% |
| Qwen3.5 9B  | `UD-Q2_K_XL`  |       4.14 |     6,522 MiB | 0.678 [0.572, 0.781] |  68/120 (56.7%) |      72.4% |    7 · 13 · 4     |     156.0 / 209.8 t/s |       1.34× |             65.2% |
| Qwen3.5 9B  | `Q3_K_M`      |       4.50 |     7,026 MiB | 0.853 [0.758, 0.933] |  95/120 (79.2%) |      91.1% |    13 · 9 · 2     |     147.8 / 215.8 t/s |       1.46× |             68.2% |
| Qwen3.5 9B  | `Q4_K_M`      |       5.47 |     7,882 MiB | 0.939 [0.878, 0.986] | 111/120 (92.5%) |     100.3% |    19 · 5 · 0     |     132.1 / 208.2 t/s |       1.58× |             68.3% |
| Qwen3.5 9B  | `Q8_0`        |       9.11 |    11,130 MiB | 0.936 [0.878, 0.981] | 108/120 (90.0%) |     100.0% |    17 · 7 · 0     |      91.8 / 163.1 t/s |       1.78× |             69.1% |

![Throughput and MTP draft acceptance across quantization levels](figures/fig3_throughput_and_mtp.png)

_Figure 3. Panel A shows controlled single-slot RTX 3090 decode throughput (`llama.cpp` `b13741`, `--parallel 1`, solid = MTP on, dotted = MTP off), annotating the `b10964` `TQ2_0` CPU-fallback cliff (`3.1 t/s`). Panel B shows concurrency-invariant MTP draft acceptance in the held-out Kubernetes repair runs._

![Paired quantization contrasts](figures/fig4_paired_quant_deltas.png)

_Figure 4. Paired per-scenario (`S = 24`) 95% bootstrap intervals for 4-bit retention vs `Q8_0`, QAT vs PTQ on Gemma 4 E4B, 2-bit/3-bit drop vs 4-bit, and headline cross-model iso-VRAM contrasts._

![Runtime GPU VRAM usage and VRAM Pareto frontier](figures/fig5_vram_usage.png)

_Figure 5. Panel A compares on-disk GGUF weight size against measured runtime GPU VRAM (`nvidia-smi`, 65K context, 1 slot, `f16` KV cache, MTP on). Panel B plots held-out macro score against runtime VRAM: Gemma 4 E2B QAT-Q4 (`2.08 GiB`) and E4B QAT-Q4 (`3.99 GiB`) claim the sub-5 GiB runtime VRAM frontier, while Qwen3.5 9B Q4 (`7.70 GiB`, `0.939`) fits inside an 8 GiB GPU._

## Limitations

- **Single agent condition (`prompt`).** Quantization was swept under `prompt` rather than all six adaptation methods; retrieval or completion checks could shift absolute scores at 3-bit/8-bit, though 2-bit Gemma 4's tool-calling failure is unlikely to be rescued by prompt-level tools.
- **Two runtime builds for `TQ2_0`.** The two Gemma 4 QAT-Q2 checkpoints ran on `llama.cpp` `b13741` (which added CUDA `TQ2_0` kernels) whereas the other 13 checkpoints ran on `b10964`. Both QAT-Q2 runs scored at the exact `0.194` no-op floor, matching PTQ-Q2 (`0.233` on `b10964`), confirming the accuracy drop is a quantization effect rather than a runtime regression.
- **Separate controlled throughput sweep.** Because held-out benchmark runs differed in multi-shard concurrency (8–12 shards on reused Q4 anchors vs 5 shards on new quantization runs), single-slot decode speed, ~3.6K-token prefill speed and VRAM were measured in a dedicated controlled sweep across all 15 checkpoints on one RTX 3090 (`b13741`, `--parallel 1`, [throughput-and-mtp.md](throughput-and-mtp.md)).

## Supporting files

- [Accuracy, iso-VRAM frontier and 2-bit failure modes](accuracy-and-frontier.md) — paired CIs, QAT vs PTQ, iso-VRAM comparisons, failure analysis and full 24-scenario table.
- [Throughput, MTP acceptance and `TQ2_0` CUDA analysis](throughput-and-mtp.md) — prefill/decode tok/s, concurrency-invariant MTP acceptance, host prompt-cache effects and `b10964` vs `b13741` `TQ2_0` diagnosis.
- [Evidence, pinned profiles and token accounting](evidence.md) — pinned HuggingFace revisions, SHA-256 digests, GGUF sizes, per-run token ledger and cross-study token accounting (`1.61B` total tokens across all 73 canonical runs).
- [full_analysis.py](full_analysis.py), [generate_figures.py](generate_figures.py), [analysis_summary.json](analysis_summary.json) — reproducible statistics and figure scripts.
