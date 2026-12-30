# Throughput, VRAM, MTP acceptance and ternary `TQ2_0` CUDA analysis

This file evaluates single-slot inference speed (`tok/s`), GPU memory footprint (`nvidia-smi` VRAM), speculative multi-token prediction (MTP) speedup and draft acceptance across all 15 quantized checkpoints on a single NVIDIA RTX 3090 (24 GB, `936 GB/s` memory bandwidth).

## 1. Why a controlled single-slot speed sweep was required

Raw per-turn decode speeds recorded during the held-out benchmark runs cannot be compared directly across quantization levels because active concurrency differed across runs: the four reused Q4 anchors from the [final evaluation](../final-evaluation/README.md) shared an RTX 3090 across 8–12 concurrent shards, whereas the 11 new quantization runs used dedicated 5-shard instances with varying slot counts and prompt lengths (`1.7K` to `458K` tokens/attempt). In addition, long-context `Qwen3.5 4B Q8_0` turns triggered synchronous multi-gigabyte host prompt-cache evictions under `llama-server`'s default 8 GiB `--cache-ram` cap.

To measure apples-to-apples speed and VRAM across all 15 checkpoints without concurrency confounds, all 15 pinned GGUFs were benchmarked sequentially on one RTX 3090 under identical conditions (`llama.cpp` CUDA `b13741`, `--parallel 1`, `--ctx-size 65536`, `--flash-attn auto`, `f16` KV cache, `cache_prompt: false`, greedy `temperature = 0`, `max_tokens = 256`) using the exact 10 fixed prompts from the [speculative decoding study](../speculative-decoding/README.md) (both MTP enabled at each model's selected `--spec-draft-n-max` and MTP disabled) plus 3 repeats of a ~3.6K-token Kubernetes manifest/event prefill prompt. Raw measurements are stored in [raw/speed-sweep-rtx3090-b13741.json](raw/speed-sweep-rtx3090-b13741.json).

## 2. Controlled single-slot RTX 3090 throughput and VRAM (15 checkpoints)

![Runtime GPU VRAM vs GGUF size and VRAM Pareto frontier](figures/fig5_vram_usage.png)

_Figure 5. Panel A compares on-disk GGUF weight size against measured runtime GPU VRAM (`nvidia-smi`, 65,536-token context, 1 slot, `f16` KV cache, MTP on). Panel B plots held-out macro score against runtime GPU VRAM, showing how Gemma 4's compact sliding-window KV footprint places Gemma 4 E2B QAT-Q4 (`2.08 GiB`) and E4B QAT-Q4 (`3.99 GiB`) on the sub-5 GiB runtime VRAM Pareto frontier while Qwen3.5 9B Q4 (`7.70 GiB`, `0.939`) fits inside an 8 GiB GPU._

| Model       | Quantization  | GGUF (GiB) | VRAM (MTP on / off) | MTP off (t/s) | MTP on (t/s) | MTP speedup | Sweep MTP acc. | Held-out MTP acc. | ~3.6K Prefill (t/s) |
| ----------- | ------------- | ---------: | ------------------: | ------------: | -----------: | ----------: | -------------: | ----------------: | ------------------: |
| Gemma 4 E2B | `QAT-Q2_K_XL` |       2.04 |   1,712 / 1,624 MiB |         293.3 |        301.8 |       1.03× |          40.9% |             26.9% |              22,864 |
| Gemma 4 E2B | `QAT-Q4_K_XL` |       2.44 |   2,126 / 2,038 MiB |         278.8 |    **388.5** |       1.39× |          48.9% |             41.8% |              23,367 |
| Gemma 4 E2B | `Q8_0`        |       4.70 |   3,322 / 3,232 MiB |         199.2 |        309.9 |       1.56× |          45.3% |             40.3% |              22,649 |
| Gemma 4 E4B | `QAT-Q2_K_XL` |       3.00 |   3,964 / 3,878 MiB |         175.4 |        284.1 |       1.62× |          62.9% |             39.5% |              10,627 |
| Gemma 4 E4B | `PTQ-Q2_K_XL` |       3.50 |   3,656 / 3,574 MiB |         180.1 |        249.3 |       1.38× |          58.6% |             47.5% |               9,957 |
| Gemma 4 E4B | `QAT-Q4_K_XL` |       3.93 |   4,090 / 4,008 MiB |         172.4 |    **283.3** |       1.64× |          58.5% |             55.4% |              10,751 |
| Gemma 4 E4B | `PTQ-Q4_K_XL` |       4.77 |   4,624 / 4,540 MiB |         151.8 |        254.3 |       1.68× |          59.3% |             52.9% |               9,960 |
| Gemma 4 E4B | `Q8_0`        |       7.63 |   6,540 / 6,458 MiB |         118.0 |        207.5 |       1.76× |          59.2% |             53.6% |              10,323 |
| Qwen3.5 4B  | `UD-Q2_K_XL`  |       1.98 |   4,834 / 4,504 MiB |         225.7 |        280.3 |       1.24× |          69.5% |             61.8% |               6,708 |
| Qwen3.5 4B  | `Q4_K_M`      |       2.64 |   5,512 / 5,156 MiB |         198.5 |    **294.4** |       1.48× |          78.3% |             62.5% |               6,513 |
| Qwen3.5 4B  | `Q8_0`        |       4.29 |   7,204 / 6,806 MiB |         153.3 |        251.0 |       1.64× |          77.9% |             65.0% |               6,589 |
| Qwen3.5 9B  | `UD-Q2_K_XL`  |       4.14 |   6,522 / 6,124 MiB |         156.0 |        209.8 |       1.34× |          75.7% |             65.2% |               4,344 |
| Qwen3.5 9B  | `Q3_K_M`      |       4.50 |   7,026 / 6,606 MiB |         147.8 |    **215.8** |       1.46× |          77.5% |             68.2% |               4,283 |
| Qwen3.5 9B  | `Q4_K_M`      |       5.47 |   7,882 / 7,432 MiB |         132.1 |        208.2 |       1.58× |          81.4% |             68.3% |               4,233 |
| Qwen3.5 9B  | `Q8_0`        |       9.11 | 11,130 / 10,596 MiB |          91.8 |        163.1 |       1.78× |          80.4% |             69.1% |               4,464 |

## 3. Key throughput, MTP and VRAM findings

1. **Without MTP, decode speed scales monotonically with weight bit-width.** Every model obeys memory-bandwidth scaling on RTX 3090 (`936 GB/s`) when speculative decoding is off: `Q4` beats `Q8_0` by **+40%** on Gemma 4 E2B (`278.8` vs `199.2 t/s`), **+46%** on Gemma 4 E4B QAT (`172.4` vs `118.0 t/s`), **+29%** on Qwen3.5 4B (`198.5` vs `153.3 t/s`) and **+44%** on Qwen3.5 9B (`132.1` vs `91.8 t/s`). `Qwen3.5 9B Q8_0` (`9.11 GiB`) decodes at `91.8 t/s`, right against the `936 / 9.79 ≈ 95.6 t/s` hardware bandwidth ceiling.
2. **MTP speedup grows monotonically with bit-width—making 4-bit the fastest format overall with MTP enabled.** Moving from 2-bit to 8-bit raises MTP speedup on every family: `1.03× → 1.39× → 1.56×` (E2B), `1.38× → 1.64× → 1.76×` (E4B), `1.24× → 1.48× → 1.64×` (Qwen 4B) and `1.34× → 1.46× → 1.58× → 1.78×` (Qwen 9B). Two effects compound: heavier higher-bit weight reads benefit more from amortizing `n_max + 1` tokens in one parallel verification pass, while 2-bit distortion degrades draft agreement (`−8.0 pp` on E2B, `−8.8 pp` on Qwen 4B, `−5.7 pp` on Qwen 9B in the controlled sweep). Consequently, with MTP enabled, **4-bit beats `Q8_0` by +17% to +37% on every model** (`388.5` vs `309.9`, `283.3` vs `207.5`, `294.4` vs `251.0`, `208.2` vs `163.1 t/s`) **and matches or beats 2-bit on every model** (only `Qwen3.5 9B Q3_K_M` edges slightly ahead at `215.8 t/s`).
3. **3.6K-token prefill is nearly invariant to weight bit-width.** At ~3.6K prompt tokens (`3,606` Gemma / `3,549` Qwen tokens), prefill is compute-bound (tensor-core GEMM after dequantization) rather than bandwidth-bound, staying flat within ±4% across 2-bit, 3-bit, 4-bit and 8-bit for each model (`~23K t/s` E2B, `~10K t/s` E4B, `~6.6K t/s` Qwen 4B, `~4.3K t/s` Qwen 9B).
4. **Live held-out MTP acceptance exposes external vs co-quantized drafter divergence.** In the 1,800 live held-out Kubernetes repair attempts (concurrency-invariant), Gemma 4's external fixed `Q8_0` MTP drafter drops by **−14.9 pp** on E2B (`41.8% → 26.9%`) and **−15.9 pp** on E4B QAT-Q2 (`55.4% → 39.5%`) when target logits distort at 2-bit. Qwen3.5's co-quantized built-in MTP head remains much steadier (`65.0% → 61.8%` on 4B; `69.1% → 65.2%` on 9B).
5. **Runtime VRAM reflects attention architecture as much as weight size.** At `65,536`-token context (`f16` KV cache, 1 slot), Gemma 4's sliding-window attention keeps KV overhead small (`2,126 MiB` total for E2B QAT-Q4 vs `2.44 GiB` file size—Gemma 4's per-layer embeddings remain partially off-GPU or compactly allocated—and `4,090 MiB` for E4B QAT-Q4), whereas Qwen3.5 allocates substantially larger runtime buffers (`5,512 MiB` for 4B Q4 vs `2.64 GiB` weights; `7,882 MiB` for 9B Q4 vs `5.47 GiB` weights; `11,130 MiB` for 9B Q8_0). Adding MTP increases VRAM by only `82–90 MiB` on Gemma 4 and `330–534 MiB` on Qwen3.5.

## 4. Ternary `TQ2_0` silent CPU fallback on `b10964` vs `b13741` CUDA recovery

An important deployment hazard surfaced while launching the two Gemma 4 QAT-Q2 checkpoints (`gemma-4-E2B-it-qat-UD-Q2_K_XL.gguf` and `gemma-4-E4B-it-qat-UD-Q2_K_XL.gguf`):

- **Root cause:** Unsloth's Gemma 4 QAT-Q2 GGUFs pack ternary `GGML_TYPE_TQ2_0` tensors (`61` tensors in E2B including the tied `token_embd` table; `2` tensors in E4B: `token_embd` and `per_layer_token_embd`). Our originally pinned `llama.cpp` CUDA build (`b10964`) lacked CUDA kernels for `TQ2_0`. Instead of raising a startup error, `llama-server` silently fell back to CPU execution for `TQ2_0` operations.
- **Measured impact on `b10964` (RTX 3090):** During the initial `gemma-4-e2b-qat-q2` attempt on `b10964`, GPU utilization stayed at **`0%`**, CPU utilization pegged at **`97.4%`**, prefill crawled at **`~21 t/s`** and decode at **`~3.1 t/s`** (completing only 52 turns in 50 minutes across 5 shards). That run was cancelled and discarded.
- **CUDA recovery on `b13741`:** Upgrading to `llama.cpp` CUDA `b13741` (which includes native CUDA `TQ2_0` kernels) restored full GPU execution on RTX 3090: CPU utilization dropped from **`97.4%` to `0.7%`**, and single-slot decode jumped **~97×** from `3.1 t/s` to **`301.8 t/s`** on E2B QAT-Q2 (`284.1 t/s` on E4B QAT-Q2), matching the hardware bandwidth curve.
