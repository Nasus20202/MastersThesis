# Hardware throughput, recovery log and raw evidence

Hardware throughput measurements, infrastructure recovery notes, analysis scripts and raw artifact index for the [final evaluation study](README.md). All 52 verified runs (24 held-out, 24 development core and 4 development empty-index RAG controls; 4,168 attempts total) are stored under [raw/](raw/), each containing `run.json`, `results.json`, all attempt JSONs and `server-vast.json`.

## Scripts and analysis artifacts

- [orchestrate-final-run.py](orchestrate-final-run.py) — sharded GitHub Actions + Vast.ai orchestration script reusing one GPU per model per phase.
- [run-empty-rag.py](run-empty-rag.py) — local runner script for the four development empty-index RAG runs against a rented RTX 3090.
- [full_analysis.py](full_analysis.py) — reproducible statistical analysis producing [analysis_summary.json](analysis_summary.json) (10,000-resample seeded bootstrap intervals, direct paired `ΔΔ` tests, empty-RAG decomposition, variance audit and throughput ledger).
- [generate_figures.py](generate_figures.py) — generates all six 300-DPI figures under [figures/](figures/).
- [generate_details.py](generate_details.py) — generates [gemma-4-e2b.md](gemma-4-e2b.md), [gemma-4-e4b.md](gemma-4-e4b.md), [qwen35-4b.md](qwen35-4b.md) and [qwen35-9b.md](qwen35-9b.md).

## RTX 3090 inference throughput, speculative decoding (MTP) and direct GPU cost

All 52 runs served `llama.cpp` CUDA `b10964` on Vast.ai RTX 3090 (24 GB) instances capped at $0.30/h (chat on port 8080 with `--spec-type draft-mtp`, EmbeddingGemma 300M on port 8081). Total spend across the study was **$19.20** ($18.23 direct run time plus host swaps and retries; $5.63 remaining of the $24.83 budget).

| Model               | Prefill (t/s) | Decode / slot (t/s) | Aggregate decode (t/s) | MTP acceptance | Held-out (6 runs) | Dev core (6 runs) | Empty-RAG (1 run) |
| ------------------- | ------------: | ------------------: | ---------------------: | -------------: | ----------------: | ----------------: | ----------------: |
| **Gemma 4 E2B**     |   1,055–2,342 |           20.2–77.3 |            156.5–239.7 |    38.6%–42.0% |             $1.27 |             $0.78 |             $0.31 |
| **Gemma 4 E4B**     |     759–1,719 |           15.9–62.1 |            104.0–168.5 |    52.8%–57.0% |             $2.05 |             $0.71 |             $0.26 |
| **Qwen3.5 4B**      |     793–1,139 |           23.5–27.1 |              87.4–90.4 |    62.3%–64.0% |             $4.26 |             $1.95 |             $0.50 |
| **Qwen3.5 9B**      |     604–1,031 |           21.1–27.3 |              53.8–72.6 |    66.8%–68.7% |             $4.55 |             $1.24 |             $0.35 |
| **Total (52 runs)** |             — |                   — |                      — |              — |        **$12.13** |         **$4.68** |         **$1.43** |

Serving LoRA adapters alongside the base model reduced per-slot decode speed by 13%–23% on Qwen3.5 (23.5 vs 27.1 t/s on 4B; 21.1 vs 27.3 t/s on 9B) and up to 50%–60% on Gemma 4 (20.2 vs 40.0 t/s on E2B; 15.9 vs 39.5 t/s on E4B, where longer contexts and higher active slot saturation compounded LoRA overhead). MTP draft acceptance stayed within 1–2 percentage points between base and LoRA conditions, confirming that the Qwen-teacher adapter preserved speculative-decoding efficiency.

## Infrastructure recovery log

No valid attempt was discarded or re-run; all five 1,800-second timeouts (three held-out Gemma FT, two development Gemma FT), turn-limit endings and token-limit endings remain in the dataset. Only attempts lost to transient Vast.ai TCP `i/o timeout` errors were retried and merged with `make benchmark-merge`:

- **Held-out `qwen35-4b / rag`:** 6 of 120 attempts lost to transient network timeouts were retried cleanly and merged with the 114 intact attempts.
- **Development `qwen35-4b / skill`:** 8 of 46 attempts lost to transient network timeouts were retried cleanly on a replacement RTX 3090 (repository revision advanced only by an unrelated TUI dependency update) and merged with the 38 intact attempts.
- **Development `qwen35-4b / empty-rag`:** 1 of 46 attempts (`networkpolicy-blocked`) lost to a network timeout was retried cleanly and merged with the 45 intact attempts.
- **Development `gemma-4-e4b / baseline`:** all 12 workflow shards (46/46 attempts, 0 errors) succeeded while the CI aggregator job timed out in queue; shards were merged locally.
- **Post-grading teardown notes:** two local `empty-rag` attempts (`gemma-4-e2b` on `statefulset-headless-service`, `qwen35-9b` on `readonly-rootfs`) hit a post-grading Docker/`kind` cleanup error after grading completed (0 inference errors); their grading records were verified and retained.

## Raw evidence directories

### Held-out runs (24 runs, 2,880 attempts, $12.13 direct GPU cost)

| Model           | Baseline                                                  | Prompt                                                  | Skill                                                  | RAG                                                  | Harness                                                  | Fine-tuning                                                   |
| --------------- | --------------------------------------------------------- | ------------------------------------------------------- | ------------------------------------------------------ | ---------------------------------------------------- | -------------------------------------------------------- | ------------------------------------------------------------- |
| **Gemma 4 E2B** | [raw](raw/held-out/gemma-4-e2b/baseline/) (32.8 m, $0.14) | [raw](raw/held-out/gemma-4-e2b/prompt/) (35.5 m, $0.15) | [raw](raw/held-out/gemma-4-e2b/skill/) (39.1 m, $0.16) | [raw](raw/held-out/gemma-4-e2b/rag/) (43.9 m, $0.18) | [raw](raw/held-out/gemma-4-e2b/harness/) (54.9 m, $0.23) | [raw](raw/held-out/gemma-4-e2b/fine-tuning/) (100.8 m, $0.42) |
| **Gemma 4 E4B** | [raw](raw/held-out/gemma-4-e4b/baseline/) (45.5 m, $0.22) | [raw](raw/held-out/gemma-4-e4b/prompt/) (49.0 m, $0.23) | [raw](raw/held-out/gemma-4-e4b/skill/) (64.6 m, $0.31) | [raw](raw/held-out/gemma-4-e4b/rag/) (48.7 m, $0.23) | [raw](raw/held-out/gemma-4-e4b/harness/) (76.1 m, $0.36) | [raw](raw/held-out/gemma-4-e4b/fine-tuning/) (146.8 m, $0.70) |
| **Qwen3.5 4B**  | [raw](raw/held-out/qwen35-4b/baseline/) (149.1 m, $0.62)  | [raw](raw/held-out/qwen35-4b/prompt/) (165.9 m, $0.69)  | [raw](raw/held-out/qwen35-4b/skill/) (180.4 m, $0.75)  | [raw](raw/held-out/qwen35-4b/rag/) (175.0 m, $0.73)  | [raw](raw/held-out/qwen35-4b/harness/) (184.5 m, $0.77)  | [raw](raw/held-out/qwen35-4b/fine-tuning/) (171.4 m, $0.71)   |
| **Qwen3.5 9B**  | [raw](raw/held-out/qwen35-9b/baseline/) (141.0 m, $0.62)  | [raw](raw/held-out/qwen35-9b/prompt/) (135.6 m, $0.60)  | [raw](raw/held-out/qwen35-9b/skill/) (224.7 m, $0.99)  | [raw](raw/held-out/qwen35-9b/rag/) (157.3 m, $0.70)  | [raw](raw/held-out/qwen35-9b/harness/) (205.0 m, $0.91)  | [raw](raw/held-out/qwen35-9b/fine-tuning/) (164.9 m, $0.73)   |

### Development runs (28 runs, 1,288 attempts, $6.11 direct GPU cost)

| Model           | Baseline                                             | Prompt                                             | Skill                                             | RAG                                             | Harness                                             | Fine-tuning                                             | Empty-RAG                                             |
| --------------- | ---------------------------------------------------- | -------------------------------------------------- | ------------------------------------------------- | ----------------------------------------------- | --------------------------------------------------- | ------------------------------------------------------- | ----------------------------------------------------- |
| **Gemma 4 E2B** | [raw](raw/development/gemma-4-e2b/baseline/) ($0.06) | [raw](raw/development/gemma-4-e2b/prompt/) ($0.06) | [raw](raw/development/gemma-4-e2b/skill/) ($0.12) | [raw](raw/development/gemma-4-e2b/rag/) ($0.11) | [raw](raw/development/gemma-4-e2b/harness/) ($0.21) | [raw](raw/development/gemma-4-e2b/fine-tuning/) ($0.22) | [raw](raw/development/gemma-4-e2b/empty-rag/) ($0.31) |
| **Gemma 4 E4B** | [raw](raw/development/gemma-4-e4b/baseline/) ($0.18) | [raw](raw/development/gemma-4-e4b/prompt/) ($0.09) | [raw](raw/development/gemma-4-e4b/skill/) ($0.08) | [raw](raw/development/gemma-4-e4b/rag/) ($0.10) | [raw](raw/development/gemma-4-e4b/harness/) ($0.10) | [raw](raw/development/gemma-4-e4b/fine-tuning/) ($0.16) | [raw](raw/development/gemma-4-e4b/empty-rag/) ($0.26) |
| **Qwen3.5 4B**  | [raw](raw/development/qwen35-4b/baseline/) ($0.31)   | [raw](raw/development/qwen35-4b/prompt/) ($0.26)   | [raw](raw/development/qwen35-4b/skill/) ($0.33)   | [raw](raw/development/qwen35-4b/rag/) ($0.36)   | [raw](raw/development/qwen35-4b/harness/) ($0.38)   | [raw](raw/development/qwen35-4b/fine-tuning/) ($0.31)   | [raw](raw/development/qwen35-4b/empty-rag/) ($0.50)   |
| **Qwen3.5 9B**  | [raw](raw/development/qwen35-9b/baseline/) ($0.19)   | [raw](raw/development/qwen35-9b/prompt/) ($0.20)   | [raw](raw/development/qwen35-9b/skill/) ($0.22)   | [raw](raw/development/qwen35-9b/rag/) ($0.19)   | [raw](raw/development/qwen35-9b/harness/) ($0.26)   | [raw](raw/development/qwen35-9b/fine-tuning/) ($0.19)   | [raw](raw/development/qwen35-9b/empty-rag/) ($0.35)   |
