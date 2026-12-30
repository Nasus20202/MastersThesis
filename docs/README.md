# Project documentation

## Documents

- [Research design](research-design.md) — research goal, questions, hypothesis, conditions, comparison principles and the development/final split.
- [Benchmark](benchmark.md) — scenario contract and lifecycle, what each condition adds, execution limits, model visibility, scoring and repeated runs.
- [Scenario catalogue](scenarios.md) — development and held-out scenarios with difficulty, setup, expected repair, grading and the disjointness of the two sets (evaluator-only).
- [Technology stack](tech-stack.md) — runner, model serving locally and on Kaggle, Modal and Vast.ai, models and sampling, retrieval, `kind` clusters and sandbox.
- [Decision log](decision-log.md) — every research and technical decision with date, status and rationale; the only place open decisions are listed.
- [Sources](sources.md) — technical documentation, papers and related work.
- [Glossary](glossary.md) — project terminology and links to further information.
- [Benchmark module](../benchmark/README.md) — local runner commands, logging and scenario configuration.

## Research evaluations

- [Literature review](research/literature-review/README.md) — Kubernetes repair evidence, limitations and annotated Zotero imports.
- [Literature search log](research/literature-review/search-log.md) — queries, database coverage, screening decisions and earlier searches.
- [Preliminary literature collection](research/literature-review/candidates.md) — 55 background and candidate publications with discovery routes.
- [Kubernetes knowledge check](research/kubernetes-knowledge-check/README.md) — evaluated Gemma 4 E4B on Kubernetes troubleshooting probes without documentation context and with fixed excerpts from the pinned Kubernetes 1.37 documentation, preserving the prompts, criteria, raw responses and runtime metadata.
- [Baseline model comparison pilot](research/baseline-model-comparison/README.md) — Gemma 4 E2B, Gemma 4 E4B, Qwen3.5 4B and Qwen3.5 9B on 10 baseline `image-pull-failure` attempts each, with results and raw evidence.
- [Baseline incident evaluation](research/baseline-behaviour/README.md) — Gemma 4 E4B baseline on five development incidents, 10 attempts per incident, with merged raw evidence.
- [Prompt selection](research/prompt-selection/README.md) — six troubleshooting prompts and two follow-up combinations compared on the development scenarios, with attempt-level evidence.
- [Skills development evaluation](research/skills-development-evaluation/README.md) — first baseline/prompt/skill comparison and the skill-only follow-up iterations, with raw evidence and configuration snapshots.
- [Multi-token prediction draft-length tuning](research/speculative-decoding/README.md) — throughput and draft-acceptance sweep over MTP off and draft lengths 1–4 for the four served models, selecting a per-model `--spec-draft-n-max`.
- [Retrieval design](research/retrieval-design/README.md) — lexical, semantic and hybrid search × two chunkings × top-k on the knowledge-check probes, selecting the RAG retrieval configuration, with frozen queries and raw evidence.
- [Skills optimization](research/skills-optimization/README.md) — pruning unused skills and adding procedural subsystem skills, compared across a stratified 18-scenario subset and full 46-scenario runs to freeze the best observed skill configuration.
- [RAG development evaluation](research/rag-development-evaluation/README.md) — RAG condition against the prompt and skill agents on the 46 development scenarios: search use, retrieval of scenario sources, an empty-index control, six candidates, failure causes, an exploratory Qwen3.5 9B comparison and raw evidence.
- [Shared settings](research/shared-settings/README.md) — stage-1 reference of the prompt agent on four models under vendor sampling and the 50-turn limits, the `KUBE_EDITOR` and file-tool variant, peak context and limit use, with raw evidence.
- [Stopping rule](research/stopping-rule/README.md) — two stopping paragraphs (P5, P6) added to the prompt agent's system prompt, compared with the current prompt on four models, 18 scenarios with three attempts each; neither changed the stopping failures, and the prompts were kept; includes a post-hoc diagnosis of why both failures persist and a local pilot of a request-check fallback (P7) for Qwen3.5 4B, which did not help.
- [Development suite on Kaggle](research/kaggle-development-suite/README.md) — all four models under baseline, prompt, skill and RAG on the 46 development scenarios with one attempt each, a Qwen concurrency sweep and three repeats for Gemma 4 E4B and Qwen3.5 9B, with raw evidence.
- [Training datasets from two teachers](research/training-dataset/README.md) — DeepSeek V4.1 Flash and Qwen3.5 9B trajectories on the 38 training scenarios under the D-054 filter: counts, review, cost, and the frozen truncated and continued trajectory variants.
- [Fine-tuning proof of concept](research/fine-tuning-proof-of-concept/README.md) — Qwen3.5 4B and Gemma 4 E4B LoRA on Modal A100 40 GB and L40S: cost per training token, memory up to 16K tokens, evaluation loss and served perplexity of the adapters, with raw evidence.
- [Fine-tuning the four models](research/fine-tuning/README.md) — LoRA adapters of the four models on each teacher's dataset: gain on unseen and trained-on scenarios, how each teacher changes when the agent stops, run-to-run noise, held-out loss per epoch and training cost, with per-model tables.
- [Validating the truncated and continued adapters](research/stopping-variant-validation/README.md) — Training-data variants of the stopping adapters: none replaces its whole-trajectory adapter, and truncation trades turn-limit endings for early stops. With raw evidence.
- [Harness development evaluation](research/harness-development-evaluation/README.md) — The Harness against its ablation on four models: its check before finishing helps only when the model knows the fix but stops early (clear gain on Gemma 4 E4B), and costs turns and tokens. With raw evidence.
- [Development summary](research/development-summary/README.md) — every adaptation method against its reference on the best available development evidence (three repeats where they exist), with score, tool calls, processed tokens and time per attempt; no new runs.
- [Final experiment predictions](research/final-predictions/README.md) — pre-freeze predictions and decision rules for all four research questions on the 24 held-out scenarios (cumulative vs baseline and incremental vs direct reference).
- [Final evaluation](research/final-evaluation/README.md) — official held-out (24 scenarios × 5 repeats) and development (46 scenarios × 1 repeat plus empty-index RAG control) evaluation of four local models across six adaptation conditions, with per-model scenario tables, diagnostic controls, throughput ledger and verified raw evidence.
- [Final evaluation diagnostic controls](research/final-evaluation-diagnostics/README.md) — post-hoc held-out diagnostic runs (10 runs, 1,200 attempts) isolating documentation retrieval (`empty-rag`), skill-free Harness (`rag-check`), and doubled turn/tool-call limits (`turn-cap-100`), with paired bootstrap intervals, figures and verified raw evidence.
- [Quantization sweep](research/quantization/README.md) — held-out accuracy, iso-VRAM Pareto frontier, QAT vs PTQ comparison, prefill/decode throughput, MTP draft acceptance and ternary `TQ2_0` CUDA analysis across 15 quantized checkpoints (2-bit to 8-bit) of the four models, with raw evidence.
