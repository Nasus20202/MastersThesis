# Throughput, MTP acceptance and ternary `TQ2_0` CUDA analysis

This file analyzes per-checkpoint prefill speed, concurrent and uncontended decode throughput (`tok/s`), speculative multi-token prediction (MTP) draft acceptance, and the hardware/kernel constraints encountered on Vast.ai RTX 3090 (24 GB) instances.

## 1. Per-checkpoint throughput and MTP telemetry

Every attempt records per-turn `llama.cpp` server timings (`prompt_n`, `prompt_ms`, `predicted_n`, `predicted_ms`, `draft_n`, `draft_n_accepted`). Because the four reused Q4 anchors ran during the [final evaluation](../final-evaluation/README.md) alongside concurrent conditions sharing an RTX 3090 (higher active request batching), whereas the 11 new quantization runs had dedicated 5-shard RTX 3090 instances, the table below reports **both**:

- **Effective concurrent decode (`dec_eff` / `p50`)**: aggregate `sum(predicted_n) / sum(predicted_ms)` and per-turn median under live multi-shard load (sensitive to concurrent batch size and host prompt-cache evictions).
- **Peak single-slot decode (`p99`)**: 99th-percentile per-turn decode speed (`predicted_n >= 16`), isolating uncontended single-request GPU decode throughput on RTX 3090.
- **MTP draft acceptance (`%`)**: `sum(draft_n_accepted) / sum(draft_n)`, which is strictly invariant to GPU batching concurrency.

| Model       | Quantization  | GGUF (GiB) | Build    | Prefill t/s | Concurrent dec. (eff / p50) | Peak dec. (`p99`) | MTP acc. | KV-cache hit | Mean dur./att |
| ----------- | ------------- | ---------: | -------- | ----------: | --------------------------: | ----------------: | -------: | -----------: | ------------: |
| Gemma 4 E2B | `QAT-Q2_K_XL` |       2.04 | `b13741` |         582 |                 69.7 / 80.5 |             140.2 |    26.9% |        92.2% |          15 s |
| Gemma 4 E2B | `QAT-Q4_K_XL` |       2.44 | `b10964` |       2,073 |                 40.0 / 38.8 |             259.0 |    41.8% |        92.0% |         105 s |
| Gemma 4 E2B | `Q8_0`        |       4.70 | `b10964` |       2,749 |                 90.2 / 87.9 |             244.4 |    40.3% |        92.2% |          54 s |
| Gemma 4 E4B | `QAT-Q2_K_XL` |       3.00 | `b13741` |         886 |                 23.9 / 23.0 |             116.8 |    39.5% |        91.1% |         136 s |
| Gemma 4 E4B | `PTQ-Q2_K_XL` |       3.50 | `b10964` |       1,568 |                 59.3 / 57.4 |             167.9 |    47.5% |        89.9% |          56 s |
| Gemma 4 E4B | `QAT-Q4_K_XL` |       3.93 | `b10964` |       1,397 |                 39.5 / 38.2 |             209.2 |    55.4% |        93.3% |         117 s |
| Gemma 4 E4B | `PTQ-Q4_K_XL` |       4.77 | `b10964` |       1,484 |                 60.8 / 58.8 |             187.6 |    52.9% |        93.6% |          71 s |
| Gemma 4 E4B | `Q8_0`        |       7.63 | `b10964` |       1,968 |                 65.8 / 64.3 |             164.1 |    53.6% |        92.7% |          65 s |
| Qwen3.5 4B  | `UD-Q2_K_XL`  |       1.98 | `b10964` |         895 |                 44.0 / 44.9 |             141.4 |    61.8% |        97.6% |         371 s |
| Qwen3.5 4B  | `Q4_K_M`      |       2.64 | `b10964` |         932 |                 27.1 / 28.0 |             126.6 |    62.5% |        97.2% |         369 s |
| Qwen3.5 4B  | `Q8_0`        |       4.29 | `b10964` |         602 |                 22.8 / 26.1 |              95.5 |    65.0% |        97.2% |         464 s |
| Qwen3.5 9B  | `UD-Q2_K_XL`  |       4.14 | `b10964` |         612 |                 31.6 / 33.3 |             101.2 |    65.2% |        97.6% |         335 s |
| Qwen3.5 9B  | `Q3_K_M`      |       4.50 | `b10964` |         639 |                 34.0 / 34.6 |              99.9 |    68.2% |        96.9% |         233 s |
| Qwen3.5 9B  | `Q4_K_M`      |       5.47 | `b10964` |         762 |                 27.3 / 27.8 |              98.5 |    68.3% |        96.1% |         254 s |
| Qwen3.5 9B  | `Q8_0`        |       9.11 | `b10964` |         711 |                 33.4 / 33.3 |              90.8 |    69.1% |        96.6% |         201 s |

## 2. Key throughput findings

1. **4-bit matches or leads peak decode throughput on RTX 3090.** Uncontended single-slot decode (`p99`) is memory-bandwidth bound at 4–8 bits, so `Q4` outperforms `Q8_0` on every model: `+6%` on Gemma 4 E2B (`259` vs `244 t/s`), `+27%` on Gemma 4 E4B QAT (`209` vs `164 t/s`), `+33%` on Qwen3.5 4B (`127` vs `96 t/s`) and `+8%` on Qwen3.5 9B (`99` vs `91 t/s`). Going below 4-bit to 2-bit gives modest or negative decode speedups (`+12%` on Qwen3.5 4B, `+3%` on Qwen3.5 9B, and **−20% to −46% slower** on Gemma 4) because irregular 2-bit super-block unpackers and ternary `TQ2_0` dequantization offset the smaller weight fetch—especially on Gemma 4 where MTP acceptance drops simultaneously.
2. **Prefill throughput peaks at 4-bit and 8-bit, not 2-bit.** Because prompt prefill is compute- and dequantization-bound (GEMM), integer `Q8_0` and `Q4_K` formats use fast DP4A/tensor-core kernels (`2,749` and `2,073 t/s` on E2B; `1,968` and `1,484 t/s` on E4B; `762` and `711 t/s` on Qwen 9B), whereas 2-bit formats incur heavy unpacking overhead (`582 t/s` E2B QAT-Q2; `886 t/s` E4B QAT-Q2; `612 t/s` Qwen 9B Q2).
3. **External vs co-quantized MTP drafters react oppositely to 2-bit quantization.**
   - **Gemma 4 (external fixed `Q8_0` MTP drafter):** At 4-bit and 8-bit, target and drafter distributions stay aligned (`41.8%` vs `40.3%` on E2B; `55.4%` QAT-Q4 and `52.9%` PTQ-Q4 vs `53.6%` Q8_0 on E4B). At 2-bit, target logits diverge sharply from the unquantized `Q8_0` drafter, dropping acceptance by **−14.9 pp** on E2B (`26.9%`) and **−15.9 pp** on E4B QAT-Q2 (`39.5%`; `−7.9 pp` on PTQ-Q2 `47.5%`).
   - **Qwen3.5 (built-in MTP head quantized inside the same GGUF):** Acceptance degrades only gently from 8-bit to 2-bit: `65.0% → 62.5% → 61.8%` (`−3.2 pp`) on 4B and `69.1% → 68.3% → 68.2% → 65.2%` (`−3.9 pp`) on 9B. Because the speculative head shares the target's quantization distortion, speculative decoding remains effective even at 2-bit.
4. **Host prompt-cache evictions explain `Qwen3.5 4B Q8_0`'s lower concurrent speed.** `Qwen3.5` uses hybrid DeltaNet recurrent states whose saved prompt-cache snapshots grow to `3.0–6.5 GiB` each at long contexts. Under `llama-server`'s default `8 GiB` RAM prompt cache (`--cache-ram`), long-context turns on `qwen35-4b-q8` triggered synchronous multi-gigabyte cache evictions whenever concurrent slots launched new turns, inflating wall-clock `eval time` (`22.8 t/s` effective concurrent vs `95.5 t/s` uncontended `p99` peak) and raising mean attempt duration to `464 s`. On `Qwen3.5 9B Q8_0`, shorter episodes (`26.0` vs `36.5` turns) kept prompt-cache snapshots smaller, sustaining `33.4 t/s` concurrent decode and `201 s` mean duration.

## 3. Ternary `TQ2_0` silent CPU fallback on `b10964` vs `b13741` CUDA recovery

An important deployment hazard surfaced while launching the two Gemma 4 QAT-Q2 checkpoints (`gemma-4-E2B-it-qat-UD-Q2_K_XL.gguf` and `gemma-4-E4B-it-qat-UD-Q2_K_XL.gguf`):

- **Root cause:** Unsloth's Gemma 4 QAT-Q2 GGUFs pack ternary `GGML_TYPE_TQ2_0` tensors (`61` tensors in E2B including the tied `token_embd` table; `2` tensors in E4B: `token_embd` and `per_layer_token_embd`). Our originally pinned `llama.cpp` CUDA build (`b10964`) did not implement CUDA kernels for `TQ2_0`. Instead of raising a startup error, `llama-server` silently fell back to CPU execution for `TQ2_0` operations.
- **Measured impact on `b10964` (RTX 3090):** During the initial `gemma-4-e2b-qat-q2` attempt on `b10964`, GPU utilization stayed at **`0%`**, CPU utilization pegged at **`97.4%`**, prefill crawled at **`~21 t/s`** and decode at **`~3.1 t/s`** (completing only 52 turns in 50 minutes across 5 shards). That run was cancelled and discarded.
- **CUDA recovery on `b13741`:** Upstream `llama.cpp` added native CUDA `TQ2_0` kernels after `b10964`. Upgrading the container image to `b13741` restored full GPU execution on the same RTX 3090 hardware: CPU utilization dropped from **`97.4%` to `0.7%`**, peak single-slot decode jumped **~45×** from `3.1 t/s` to **`140.2 t/s`** on E2B QAT-Q2 (`116.8 t/s` on E4B QAT-Q2), and prefill jumped **28×** to `582 t/s` (`886 t/s` on E4B QAT-Q2). Even with native CUDA `TQ2_0` kernels, however, `TQ2_0` remains slower than `PTQ-Q2` (`167.9 t/s` peak, `1,568 t/s` prefill on E4B) and `QAT-Q4` (`209.2–259.0 t/s` peak).
