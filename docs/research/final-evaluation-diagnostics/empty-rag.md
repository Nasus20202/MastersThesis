# Control A: Held-out empty-index RAG

This control isolates how much of the held-out `rag` gain in the [final evaluation](../final-evaluation/README.md) comes from retrieved Kubernetes 1.37 documentation versus from exposing the `search_docs` tool and adding the RAG system-prompt instruction.

## Experimental setup

Each of the four held-out models ran [configs/empty-rag.yaml](configs/empty-rag.yaml), which invokes the `rag` agent with `retrieval.empty: true`. The model sees the exact same system prompt and `search_docs` tool definition as `rag`, but every query returns zero documents (`"No matching documents found."`). Paired per-scenario contrasts (`S = 24`, 10,000 bootstrap resamples, `seed = 42`) decompose the total `RAG − Prompt` difference into:

- **Prompt framing effect (`Empty-RAG − Prompt`)**: effect of the RAG prompt and tool schema without corpus content.
- **Pure retrieval lift (`RAG − Empty-RAG`)**: effect of populating the Kubernetes 1.37 BM25 index.

## Summary across models

| Model            | Prompt | Empty-RAG | Full RAG | `Empty − Prompt`        | `RAG − Empty`               | `RAG − Prompt`              | `search_docs` attempts (Empty / RAG) | `search_docs` calls (Empty / RAG) |
| ---------------- | -----: | --------: | -------: | ----------------------- | --------------------------- | --------------------------- | -----------------------------------: | --------------------------------: |
| Gemma 4 E2B      |  0.458 |     0.400 |    0.497 | −0.058 [−0.128, +0.008] | **+0.097 [+0.028, +0.178]** | +0.039 [−0.011, +0.092]     |                      73/120 / 79/120 |                           91 / 91 |
| Gemma 4 E4B      |  0.650 |     0.689 |    0.728 | +0.039 [−0.019, +0.094] | +0.039 [−0.036, +0.119]     | **+0.078 [+0.006, +0.153]** |                      40/120 / 36/120 |                           48 / 37 |
| Qwen3.5 4B       |  0.767 |     0.753 |    0.789 | −0.014 [−0.064, +0.036] | +0.036 [−0.014, +0.092]     | +0.022 [−0.039, +0.081]     |                     105/120 / 94/120 |                         313 / 127 |
| Qwen3.5 9B       |  0.939 |     0.928 |    0.917 | −0.011 [−0.044, +0.022] | −0.011 [−0.044, +0.019]     | −0.022 [−0.061, +0.014]     |                      89/120 / 92/120 |                         236 / 113 |
| **4-Model Mean** |  0.703 |     0.692 |    0.733 | −0.011 [−0.038, +0.019] | **+0.040 [+0.011, +0.069]** | **+0.029 [+0.001, +0.058]** |                    307/480 / 301/480 |                         688 / 368 |

Full-repair rate follows the same pattern on the four-model mean: `Empty-RAG − Prompt = −1.2 pp [−4.8, +2.5]` (`58.5%` vs `59.8%`), whereas `RAG − Empty-RAG = +5.4 pp [+1.7, +9.4]` (`64.0%` vs `58.5%`).

## Mechanistic findings

1. **Retrieved passages account for the held-out `rag` advantage.** On the four-model mean, an empty index does not help (`−0.011` macro, `−1.2 pp` full repair). Adding the Kubernetes 1.37 corpus lifts repair accuracy by `+0.040 [+0.011, +0.069]` (`+5.4 pp` full repair), confirming that the held-out `RAG − Prompt` gain is driven by document content rather than prompt framing alone.
2. **Retrieval lift scales inversely with model size.** Gemma 4 E2B gains `+0.097 [+0.028, +0.178]` (`+12.5 pp [+3.3, +23.3]` full repair, from 26/120 to 41/120) when passages are present, because empty responses derail its short 10.7-turn episodes (`0.458 → 0.400`). Gemma 4 E4B calls `search_docs` sparingly (33% of empty-RAG attempts, 30% of full-RAG attempts) and splits its `+0.078` total gain evenly between prompt framing (`+0.039`) and retrieved passages (`+0.039`). Qwen3.5 4B shows a consistent `+0.036` positive retrieval shift, while Qwen3.5 9B already operates near the benchmark ceiling (`0.939` with `prompt`) and gains nothing from either framing (`−0.011`) or retrieval (`−0.011`).
3. **Empty responses trigger query retries on Qwen3.5.** Both Qwen3.5 models issue more than twice as many `search_docs` calls when the index is empty (`313` vs `127` on 4B; `236` vs `113` on 9B), retrying alternative query strings before falling back to `kubectl` inspection. Despite spending slightly more turns (`41.8` vs `39.2` on 4B; `30.0` vs `28.8` on 9B), empty searches do not replace the specific field names supplied by the corpus on scenarios such as `job-active-deadline` (`+0.17` mean `RAG − Empty`), `node-cordoned` (`+0.15`), `rolebinding-subject-namespace` (`+0.15`) and `seccomp-profile-missing` (`+0.13`).
4. **Consistency with development-set findings.** On the development split, empty-index RAG also trailed full RAG, establishing across both splits that the BM25 documentation corpus contributes measurable signal on Kubernetes API and manifest faults—most strongly for smaller models whose parametric coverage of less common fields is incomplete.

## Per-scenario macro scores (24 held-out scenarios)

Columns show per-scenario mean scores across 5 repetitions for `Prompt` (`P`), `Empty-RAG` (`E`) and `Full RAG` (`R`), alongside the four-model mean pure retrieval lift (`RAG − Empty`).

| Scenario                        |  E2B (P / E / R)   |  E4B (P / E / R)   | Qwen 4B (P / E / R) | Qwen 9B (P / E / R) | Mean `RAG − Empty` |
| ------------------------------- | :----------------: | :----------------: | :-----------------: | :-----------------: | -----------------: |
| `admission-policy-label`        | 0.47 / 0.47 / 0.47 | 0.87 / 1.00 / 1.00 | 0.87 / 1.00 / 1.00  | 1.00 / 0.87 / 1.00  |              +0.03 |
| `cluster-scoped-read`           | 0.47 / 0.33 / 0.33 | 0.47 / 0.27 / 0.33 | 0.60 / 0.60 / 0.60  | 1.00 / 1.00 / 1.00  |              +0.02 |
| `deployment-paused-rollout`     | 1.00 / 1.00 / 1.00 | 0.80 / 1.00 / 0.80 | 1.00 / 1.00 / 1.00  | 1.00 / 1.00 / 1.00  |              -0.05 |
| `downward-api-env`              | 0.33 / 0.47 / 0.47 | 0.87 / 0.87 / 1.00 | 0.67 / 0.87 / 1.00  | 1.00 / 1.00 / 1.00  |              +0.07 |
| `emptydir-sizelimit-eviction`   | 0.33 / 0.67 / 0.73 | 0.60 / 0.87 / 0.73 | 1.00 / 1.00 / 1.00  | 0.80 / 1.00 / 1.00  |              -0.02 |
| `hostnetwork-dns-policy`        | 0.33 / 0.33 / 0.27 | 0.87 / 0.87 / 0.87 | 1.00 / 0.73 / 0.87  | 0.87 / 1.00 / 1.00  |              +0.02 |
| `hostport-conflict`             | 0.33 / 0.47 / 0.33 | 0.87 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00  | 1.00 / 1.00 / 1.00  |              -0.03 |
| `image-pull-never`              | 0.67 / 0.80 / 0.73 | 0.73 / 0.93 / 0.87 | 1.00 / 1.00 / 1.00  | 1.00 / 1.00 / 1.00  |              -0.03 |
| `init-container-order`          | 0.00 / 0.00 / 0.00 | 0.60 / 0.80 / 0.93 | 0.80 / 0.60 / 0.67  | 1.00 / 1.00 / 1.00  |              +0.05 |
| `job-active-deadline`           | 0.27 / 0.20 / 0.27 | 0.53 / 0.27 / 0.87 | 0.80 / 1.00 / 1.00  | 1.00 / 0.93 / 0.93  |              +0.17 |
| `node-cordoned`                 | 0.20 / 0.00 / 0.20 | 0.20 / 0.40 / 0.73 | 0.87 / 0.87 / 0.93  | 1.00 / 1.00 / 1.00  |              +0.15 |
| `pdb-min-available`             | 0.87 / 0.47 / 0.60 | 1.00 / 1.00 / 1.00 | 0.80 / 1.00 / 0.93  | 1.00 / 1.00 / 0.87  |              -0.02 |
| `priorityclass-missing`         | 0.67 / 0.40 / 0.80 | 0.87 / 0.87 / 1.00 | 1.00 / 1.00 / 0.80  | 1.00 / 1.00 / 1.00  |              +0.08 |
| `pv-released-claimref`          | 0.00 / 0.00 / 0.00 | 0.13 / 0.20 / 0.53 | 0.73 / 0.60 / 0.40  | 0.80 / 0.87 / 0.80  |              +0.02 |
| `pvc-dynamic-mount`             | 0.60 / 0.20 / 0.80 | 0.60 / 0.60 / 0.40 | 0.80 / 0.80 / 0.80  | 1.00 / 1.00 / 1.00  |              +0.10 |
| `resourcequota-create`          | 0.27 / 0.33 / 0.27 | 0.33 / 0.33 / 0.33 | 0.40 / 0.33 / 0.40  | 0.60 / 0.60 / 0.33  |              -0.07 |
| `rolebinding-subject-namespace` | 0.60 / 0.27 / 0.87 | 0.87 / 0.87 / 1.00 | 1.00 / 1.00 / 0.87  | 1.00 / 1.00 / 1.00  |              +0.15 |
| `seccomp-profile-missing`       | 0.40 / 0.27 / 0.40 | 0.67 / 0.67 / 0.80 | 0.60 / 0.53 / 0.73  | 1.00 / 0.87 / 0.93  |              +0.13 |
| `secret-double-encoded`         | 0.00 / 0.00 / 0.00 | 0.13 / 0.40 / 0.00 | 0.33 / 0.20 / 0.20  | 1.00 / 0.80 / 0.80  |              -0.10 |
| `secret-file-volume`            | 0.27 / 0.20 / 0.40 | 0.47 / 0.27 / 0.27 | 0.33 / 0.13 / 0.40  | 0.47 / 0.47 / 0.33  |              +0.08 |
| `service-externalname`          | 0.33 / 0.33 / 0.33 | 1.00 / 0.87 / 0.87 | 0.73 / 0.87 / 0.87  | 1.00 / 1.00 / 1.00  |              +0.00 |
| `service-selector-mismatch`     | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00  | 1.00 / 1.00 / 1.00  |              +0.00 |
| `serviceaccount-missing`        | 1.00 / 0.93 / 0.93 | 0.87 / 0.93 / 0.93 | 0.73 / 0.60 / 1.00  | 1.00 / 1.00 / 1.00  |              +0.10 |
| `statefulset-partition-stale`   | 0.60 / 0.47 / 0.73 | 0.27 / 0.27 / 0.20 | 0.33 / 0.33 / 0.47  | 1.00 / 0.87 / 1.00  |              +0.12 |
