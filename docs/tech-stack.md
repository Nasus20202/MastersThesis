# Technology stack

## Document scope

This document describes the technologies used to build and run the benchmark.

Research motivation and comparison logic are described in [research-design.md](research-design.md). Benchmark execution and scoring are described in [benchmark.md](benchmark.md). Supporting references are collected in [sources.md](sources.md).

## Benchmark runner

The benchmark runner and experiment orchestration are implemented in Go as a CLI tool.

The runner coordinates the benchmark lifecycle, invokes model execution, exposes condition-specific capabilities, collects verification results and preserves raw run data.

## Model execution

The model is served locally through `llama.cpp` in Docker.

The Vulkan backend is the initial execution target. The current reproducible implementation uses `ghcr.io/ggml-org/llama.cpp:server-vulkan-b13741` at digest `sha256:980b9747963bf9cfbd58845e547f09974cd201a19369505d880b33144d2877be` (upgraded from `b10964` after the final evaluation to add CUDA `TQ2_0` support for the quantization sweep).

The local execution host has an AMD Ryzen 5 3600 CPU (6 cores, 12 threads), 32 GiB RAM and an AMD Radeon RX 5700 GPU with 8 GiB VRAM.

Large development runs used Kaggle sessions with two T4 GPUs (served by [KaggleInferenceServer](https://github.com/Nasus20202/KaggleInferenceServer) via `benchmark-kaggle.yaml`) and Modal A10 instances (`benchmark-modal.yaml`). The final experiment runs exclusively on rented Vast.ai RTX 3090 (24 GB) GPUs (D-076) using the pinned CUDA image in `inference/docker-compose.cuda.yaml` via `benchmark-vast.yaml`, with `inference/serve.sh all` serving both the chat router (port 8080) and `llama-embedding` (port 8081) on the same GPU while GitHub Actions runners execute the sharded `kind` clusters. One rental per model and scenario set preloads both the base model and its Qwen3.5 9B teacher LoRA adapter (`extra_profiles`), reuses the instance across conditions, and destroys it on the final run (`destroy_instance=true`). Scores do not depend on the hardware; times do, so final times come from one hardware type and are never mixed with development hosts.

## Speculative decoding

Every model profile serves with multi-token prediction enabled (`--spec-type draft-mtp`), which changes decoding speed rather than the generated text. It applies to all conditions and can be disabled with `LLAMA_SPEC_TYPE=none`.

Qwen 3.5 artifacts carry the prediction layer inside the target file. Gemma 4 publishes its drafter as a separate model, served as GGUF by the same repository as the target. Because a drafter belongs to one target, it is attached per model through the llama.cpp router preset `benchmark/models-preset.ini`; drafters are downloaded under `benchmark/models/drafts/`.

Decoding throughput and draft acceptance are recorded per condition, because acceptance depends on the model and on how repetitive a condition's output is.

## Retrieval

The RAG condition searches the frozen corpus through SQLite indexes built by `benchmark/cmd/retrieval`: FTS5 for lexical (BM25) search and sqlite-vec for exact vector search, combined by reciprocal rank fusion in hybrid mode. SQLite is accessed through `mattn/go-sqlite3` built with the `sqlite_fts5` tag; sqlite-vec is linked through its cgo bindings.

Embeddings are produced by EmbeddingGemma 300M, served by a separate `llama-embedding` llama.cpp service (port 8081, same pinned image as the model router), so embedding does not occupy a model-router slot. The model, revision and hash are pinned in `benchmark/retrieval.env`. Indexes are gitignored, rebuilt with `make retrieval-index`, and record the corpus revision and embedding artifact they were built from. The selected configuration is described in [the retrieval design study](research/retrieval-design/README.md).

## Models

The research uses four models, each selected by a profile under `benchmark/model-profiles/` (D-037):

| Profile       | Model       | Served artifact                                                                        |
| ------------- | ----------- | -------------------------------------------------------------------------------------- |
| `gemma-4-e2b` | Gemma 4 E2B | [unsloth Gemma 4 E2B QAT GGUF](https://huggingface.co/unsloth/gemma-4-E2B-it-qat-GGUF) |
| `gemma-4-e4b` | Gemma 4 E4B | [unsloth Gemma 4 E4B QAT GGUF](https://huggingface.co/unsloth/gemma-4-E4B-it-qat-GGUF) |
| `qwen35-4b`   | Qwen3.5 4B  | [unsloth Qwen3.5 4B MTP GGUF](https://huggingface.co/unsloth/Qwen3.5-4B-MTP-GGUF)      |
| `qwen35-9b`   | Qwen3.5 9B  | [unsloth Qwen3.5 9B MTP GGUF](https://huggingface.co/unsloth/Qwen3.5-9B-MTP-GGUF)      |

Not every run must use all four. Results are reported per model and never mixed silently across models. Exact repositories, revisions and file hashes are pinned in the profiles, and the shared runtime configuration is maintained in `benchmark/config.env`. These four artifacts and their Qwen3.5 9B teacher LoRA adapters are frozen for final evaluation (D-063, D-076). A fifth, larger model (Gemma 4 12B) was considered and not added (D-050).

## Sampling

Each model uses its vendor's recommended sampling, the same in every condition (D-038). The values are set per model in the router preset `benchmark/models-preset.ini`; parameters the vendor does not name are disabled rather than left to llama.cpp defaults.

| Model   | Temperature | Top-p | Top-k | Min-p | Presence penalty | Source                                                       |
| ------- | ----------: | ----: | ----: | ----: | ---------------: | ------------------------------------------------------------ |
| Gemma 4 |         1.0 |  0.95 |    64 |     0 |                0 | Model card "Sampling Parameters"                             |
| Qwen3.5 |         1.0 |  0.95 |    20 |     0 |              1.5 | Model card "Best Practices", thinking mode for general tasks |

Before the first attempt, a benchmark run reads the values llama-server applies to the profile's model from `/props` and stores them in `run.json`, so a run records the sampling it actually used. The router reads the preset at startup: after changing it, recreate the server with `make llama-stop llama-start`.

## Kubernetes environment

Each attempt runs in a fresh, disposable single-node `kind` cluster on Kubernetes 1.37; the node image is pinned by digest in the cluster profiles under `benchmark/kind/`. The profiles and per-scenario add-ons are listed in [scenarios.md](scenarios.md).

## Local image cache and registry

Disposable `kind` clusters do not share an image store, so the benchmark runs local registries as pull-through caches, avoiding a fresh upstream pull of the same pinned images on every attempt. The caches run as containers on the `kind` Docker network and persist their data.

Registry mirrors are part of the cluster profile: the profiles under `benchmark/kind/` declare `containerdConfigPatches` mirrors for `docker.io`, `quay.io` and `ghcr.io` that point at the matching cache with the upstream as a fallback endpoint. The `default` and `calico` profiles mirror the shared caches; the specialized `registry` profile additionally mirrors the in-cluster registry that the image scenarios deploy in `prepare`.

The shared caches are local benchmark infrastructure declared in the benchmark Docker Compose stack. They are not part of any model-visible condition.

## Execution sandbox

Model commands run in a disposable Docker sandbox.

Bash is exposed to the model as the primary raw execution interface. The sandbox provides the command-line tools required by the relevant benchmark condition, including `kubectl` for Kubernetes interaction.

The sandbox has no interactive editor. `KUBE_EDITOR` points at a script that makes `kubectl edit` fail at once with a hint to export the manifest, change it and apply it (D-041). The `read_file`, `write_file` and `edit_file` tools run through the same sandbox boundary as bash.

The sandbox image is built only when it is missing; after changing its Dockerfile, remove the image so the next run rebuilds it.

The sandbox boundary should prevent access to the host environment.

## Evaluator setup environment

Scenario setup, fault handling and grading run in a pinned `benchmark-setup` container instead of on the host. It reuses the sandbox Docker integration with different flags: it joins the shared `kind` network, mounts the repository read-only and the internal kubeconfig directory read-write, and runs unhardened with outbound network access. It pins `kubectl`, `helm` and `skopeo`, and the registry-seeding scripts use `skopeo` rather than a Docker daemon. This is trusted evaluator tooling, not the model boundary.

## Adaptation-specific components

The adaptation methods may add the following components:

- prompt condition: an approved system prompt,
- skill condition: prepared procedural skill content,
- RAG condition: an embedding and retrieval pipeline over the frozen common experiment corpus recorded in [sources.md](sources.md),
- fine-tuning condition: a LoRA adapter per adapted model, trained with transformers + PEFT on Modal from the code in `finetune/` (D-052, D-053, D-059), on trajectories of two teachers: Qwen3.5 9B on Kaggle and DeepSeek V4.1 Flash through its official API with the `benchmark/model-profiles/deepseek-flash.env` profile (D-054); the benchmark serves each adapter with llama.cpp `--lora` next to the unchanged base model file (KaggleInferenceServer 1.4.0 downloads it from its private Hugging Face repository with a read-only token), one profile per adapter, for example `gemma-4-e4b-lora-qwen35-9b-data`,
- harness condition: the skill and retrieval components together, plus checks and tools implemented in the runner (D-048); no external knowledge access. The patch syntax check and the server-side dry-run run as a small Go program (`benchmark/cmd/kubectl-guard`) that the runner mounts in front of `kubectl` inside the sandbox.

These components are benchmark conditions, not separate execution stacks. They reuse the common runner, environment and result format.

## Version and provenance records

Before final evaluation, record:

- Go version and runner revision,
- Docker version and image digests,
- kind version,
- Kubernetes version, node image and cluster configuration,
- local registry image digest,
- llama.cpp image and revision,
- sandbox filesystem, network, privilege and resource policies,
- model repository, revision and file hash,
- drafter repository, revision and file hash,
- quantization, decoding and runtime parameters,
- retrieval and embedding artifacts,
- fine-tuning base checkpoints, dataset revision, training configuration and adapter hashes,
- harness prompt, mechanism settings and tool definitions.
