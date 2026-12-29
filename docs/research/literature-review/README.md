# Language model agents for Kubernetes incident repair

Bounded systematic literature review, 28 December 2026. Working draft for researcher verification.

**What changes when an agent has to restore a service rather than propose a fix?** In one live cluster study, independent checks contradicted 72 of 80 claims of success. In another, an agent detected 90.9% of faulty states but achieved verified recovery on 52.7% of tasks. The two studies tested different models and faults. Both show why the endpoint matters. [Barros, Tables III–IV](https://doi.org/10.5281/zenodo.25140310) · [SWEOps-Bench, Tables 3–4](https://arxiv.org/abs/2611.06099v1)

The [reading collection](review.bib) contains **nine repair studies**, one study of action selection and five supporting comparisons. The [extraction table](search-results/extraction.csv) gives the model, comparator, sample, result, repetitions, limitation and PDF location for each finding.

## Questions

The review follows the four [thesis questions](../../research-design.md#research-questions). It asks which adaptation comparisons have been made on running systems, what counted as complete or partial repair, whether repeated runs agreed, and what success cost in time, actions or computation.

## Method

The [search log](search-log.md) records two searches across four sources and a narrower title check. The [preliminary collection](candidates.md) supplied additional records from web searches, citation tracing and direct lookups. These are separate discovery routes. The review did not retrospectively attribute the preliminary papers to the new queries.

**Eligibility.** English or Polish reports from 2022 through the search date qualified for the repair synthesis if they compared models, interventions or operating conditions, involved an LLM agent acting on a running Kubernetes or Kubernetes-hosted service, and measured mitigation after an action. Reported alert clearance qualifies as a proxy, not as proof of service recovery. Preprints and technical reports were eligible. Publication status alone did not determine quality. Although Polish reports were eligible, all database and catalogue queries were phrased in English ([search-log.md](search-log.md#review-searches)), so Polish-only reports without English metadata could be missed.

**Selection.** Screening used titles, available abstracts and bibliographic records, followed by inspection of methods and results in available full texts. Matching used DOI, version-independent arXiv ID and normalized title, with author and version checks for ambiguous pairs. The first record identifies the group; the extracted version can differ. For example, XA01 finds the AIOpsLab preprint, while the notes use the MLSys paper. The register preserves both.

Studies limited to diagnosis, static manifests, plans or simulated infrastructure did not qualify as repair evidence. One live study measured action targeting rather than resolution. Five deliberately selected supporting studies describe prompt structure, command repair, skills or training. They are not a systematic sample of the wider adaptation literature.

| Stage                 | Records | Accounting                                                |
| --------------------- | ------: | --------------------------------------------------------- |
| Retrieved             |     150 | 95 new positions and 55 preliminary records               |
| Screened              |     137 | 13 duplicate or alternate records removed                 |
| Taken forward         |      26 | 111 excluded at initial screening                         |
| Assessed in full text |      18 | 8 unresolved, not counted as exclusions                   |
| Reading collection    |      15 | 3 excluded at full text; 9 repair, 1 targeting, 5 context |

Every position has a disposition in [screening.csv](search-results/screening.csv). `canonical_id` points duplicate records to their decision. The full-text exclusions were a single demonstration (OA02), pull requests without verified deployment (OA11) and a simulation (CA05). The [requests](search-results/requests.csv) and register can be joined on `query_id`; `L` denotes the ordered preliminary bibliography.

**Appraisal.** For each comparison, check what the verifier observes, whether the model and budget are held constant, whether repetitions are independent of retries and whether the reported cost includes failures. The notes record uncertainties rather than assigning a numerical quality score. Results are compared within studies. Shared benchmarks, different success criteria and unequal budgets rule out treating their percentages as independent estimates of one effect.

## Findings

### Summary of included studies

The nine direct repair studies, one action-targeting boundary study and five supporting comparisons from [extraction.csv](search-results/extraction.csv) are summarized below by research question (RQ1: repair effectiveness, RQ2: complete vs partial recovery, RQ3: repeatability, RQ4: cost).

| Study                                                                                                                                                | Role     | Focus             | RQs        | Models                                               | Sample                                                 | Endpoint & key result                                                                                          | Main limitation                                                                    |
| ---------------------------------------------------------------------------------------------------------------------------------------------------- | -------- | ----------------- | ---------- | ---------------------------------------------------- | ------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| [Guardrails](https://doi.org/10.5281/zenodo.25140310) (`barros2026`)                                                                                 | Direct   | Permissions       | 1, 2, 3    | Qwen3 4B, Qwen2.5-Coder 3B, Llama 3.2 3B (quantized) | 10 k3s faults × 3 models × 3 permissions × 5 seeds     | Independent checks: 16/450 resolved; 72/80 success claims false                                                | Permission changes alter available actions rather than model knowledge             |
| [agent-breakage](https://arxiv.org/abs/2605.23058v1) (`odmark2026`)                                                                                  | Direct   | Retrieval         | 1, 2, 3, 4 | Emily (Claude Sonnet 4.6)                            | 3 injected faults × 20 runs/arm (120 total)            | Composite (fix = 30%): 0.801 vs 0.762 (+0.039, n.s.); readiness probe −0.032                                   | Three selected faults; composite change is not a repair-rate gain                  |
| [KubeLLM](https://doi.org/10.1109/cloud-summit64795.2025.00024) (`dejesus2025`)                                                                      | Direct   | Harness           | 1, 3, 4    | o3-mini, GPT-4o, Gemini 1.5 Flash, Llama 3.3 70B     | 8 Minikube tasks                                       | Config + pod `Running`: o3-mini + memory 97.5% (59.2 s, USD 0.02); GPT-4o self-eval 0% → 75% on liveness probe | Configurations differ in backend/cost; running pod need not serve traffic          |
| [Agent-MIRUPD](https://doi.org/10.21203/rs.3.rs-10499343/v1) (`rasouli2026`)                                                                         | Direct   | Prompt context    | 1, 4       | GPT-4o                                               | Social Network & Hotel Reservation functional failures | Mitigation accuracy: 70.0% correct context, 50.0% none, 33.3% wrong (60.3 s vs 66.8 s)                         | Correct context conditions on upstream diagnostic success                          |
| [AIOpsLab](https://proceedings.mlsys.org/paper_files/paper/2025/hash/d1f9e4a9f109b6e8b75ed362736f22ec-Abstract-Conference.html) (`chen2025aiopslab`) | Direct   | Harness           | 1, 2, 4    | GPT-3.5 / GPT-4 Turbo family                         | Live microservice mitigation subset                    | Task-specific checks: Flash 54.55% (216.4 s) vs ReAct 36.36% (67.2 s)                                          | Four task levels are separate problems; no per-task dispersion                     |
| [STRATUS](https://arxiv.org/abs/2506.02009v2) (`chen2025`)                                                                                           | Direct   | Harness           | 1, 3, 4    | GPT-4o, GPT-4o-mini, Llama 3.3 70B                   | 13 AIOpsLab mitigation problems; ITBench               | Mitigation + rollback: 69.2% vs 46.2% (811.9 vs 223.3 s; USD 0.877 vs 0.206)                                   | Budgets/retries differ; reuses existing benchmarks                                 |
| [ITBench](https://proceedings.mlr.press/v267/jha25a.html) (`jha2025`)                                                                                | Direct   | Model & traces    | 1, 3, 4    | GPT-4o, Granite 3.1 8B, Llama 3.1 8B / 3.3 70B       | 42 SRE settings (21 with/without traces) × 10 runs     | Alert clearance pass@1: GPT-4o 11.43%, Llama 8B 1.98%, Granite 8B 0.24%                                        | Trace variants share scenarios; alert clearance ≠ durable repair                   |
| [SREGym](https://arxiv.org/abs/2605.07161v2) (`clark2026`)                                                                                           | Direct   | Noise & harness   | 1, 2, 3, 4 | Claude Sonnet 4.6, Kimi K2.5, GPT-5.4                | 90 live problems × 3 runs                              | Mitigation 78.5% → 65.5%, joint 54.8% → 40.2% under noise (771 → 885 s incl. 1,800 s timeouts)                 | Joint metric uses model judge; 3-run mean hides all-run reliability                |
| [SWEOps-Bench](https://arxiv.org/abs/2611.06099v1) (`chen2026`)                                                                                      | Direct   | Code repair       | 1, 2, 4    | 6 agent/model pairs (incl. Claude Code + Sonnet 5)   | 55 operator defects across 16 projects (1 run)         | Functional recovery: 90.9% faulty-state detection vs 52.7% recovery (range 14.5–52.7%)                         | Repairs operator source code; single run prevents repeatability estimate           |
| [ARBITER](https://arxiv.org/abs/2607.19182v2) (`habibi2026`)                                                                                         | Boundary | Guarded execution | 2, 3, 4    | Claude Sonnet 4.6 (gated) vs deterministic planner   | DeathStarBench CPU pressure × 5 replicates             | Correct target in 5/5 runs vs 0/5 resource-only; median p99 4.39 s vs 2.39 s                                   | Target accuracy is not complete recovery; rollback tests use deterministic planner |
| [RAG-Repair](https://arxiv.org/abs/2510.17874v1) (`tsay2025`)                                                                                        | Context  | Retrieval         | 1, 2       | 11 models (incl. Llama 3.1 8B, Granite 3.2 8B)       | 772 failed `kubectl` commands                          | Exit code 0: Llama 8B 0.557 → 0.627; Granite 8B 0.557 → 0.387                                                  | Valid command exit does not verify cluster recovery                                |
| [KARMA](https://aclanthology.org/2026.emnlp-demos.55/) (`ouyang2026`)                                                                                | Context  | Prompt            | 1, 2, 3    | Claude Sonnet 5                                      | 28 stateful workflows × 3 repeats                      | Stage passes: 21.3 labeled, 21.0 progressive, 18.3 unlabeled (SD 0.6–2.1)                                      | Mixed operations rather than incident-only recovery; model regression judge        |
| [SkillsBench](https://arxiv.org/abs/2602.12670v4) (`li2026`)                                                                                         | Context  | Skills            | 1, 3       | 18 model/harness pairs                               | 87 tasks across domains (3 trials)                     | Binary task pass: 33.9% → 50.5% (+16.6 pp)                                                                     | Averages across heterogeneous domains/configurations, not single-skill lift        |
| [SWE-Skills-Bench](https://arxiv.org/abs/2603.15401v2) (`han2026`)                                                                                   | Context  | Skills            | 1, 2       | Codex & Claude Code (3 models)                       | 98 skills × 10 requirements × 4 configs (3,920 pairs)  | Fraction of checks passed: 76.59% → 76.93%; no significant effect on 92/98 skills                              | Partial check ratio differs from binary pass; non-significance ≠ equivalence       |
| [EffectWorld](https://arxiv.org/abs/2610.35981v1) (`kovalenko2026`)                                                                                  | Context  | Fine-tuning       | 1, 2       | Qwen3-4B-2507                                        | 775 held-out hard simulated tasks                      | Simulated predicates: 51.7% → 81.5%; BFCL non-live fell 88.0% → 84.8%                                          | Synthetic tools; transfer differs across benchmarks                                |

### 1. Adaptation and repair

The closest controlled retrieval comparison is [agent-breakage](https://arxiv.org/abs/2605.23058v1), §5.4. With 20 runs per arm on each of three faults, postmortem retrieval raised the mean composite score from 0.762 to 0.801 over a control supplying no retrieved text. The pooled difference was not statistically significant, and the readiness-probe scenario moved in the opposite direction (−0.032). The thesis adapts this control principle to an empty-index RAG baseline (`empty-rag`) that keeps the search prompt and `search_docs` tool intact against an empty SQLite index, separating the value of retrieved Kubernetes product documentation from prompt and tool-ordering effects.

[Agent-MIRUPD](https://doi.org/10.21203/rs.3.rs-10499343/v1), Table 10, reports 70.0% mitigation accuracy with correct diagnostic context, 50.0% without it and 33.3% with incorrect context. This comparison conditions on the quality of the preceding diagnosis. It does not estimate the benefit of supplying an agent's own diagnosis unconditionally.

[KubeLLM](https://doi.org/10.1109/cloud-summit64795.2025.00024), Tables I–II, illustrates variation by task. With GPT-4o as the tools agent and no memory, self-evaluation changed liveness-probe success from 0% to 75%, but environment-variable success fell from 85% to 70%. Its best reported average, 97.5%, came from a single o3-mini agent with memory.

### 2. What counts as recovery?

| Observation                 | Example                                                                                                                                      | What remains unknown                                        |
| --------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------- |
| Correct action target       | [ARBITER](https://arxiv.org/abs/2607.19182v2), Fig. 8: Sonnet and the deterministic controller each targeted the correct service in 5/5 runs | Whether the service met its objective afterwards            |
| Alert cleared               | [ITBench](https://proceedings.mlr.press/v267/jha25a.html), Table 4: GPT-4o achieved 11.43% mitigation pass@1                                 | Whether the fault would recur                               |
| Configuration and pod state | KubeLLM checks the files and the `Running` state                                                                                             | Whether clients can use the affected function               |
| Functional recovery         | SWEOps-Bench requires a recovery declaration and applicable build, deployment, fault, regression and functional checks                       | Whether a different repair task would have the same outcome |

Partial scores need similar care. In agent-breakage, the fix itself carries 30% of the score; diagnosis, detection and absence of regressions account for the rest. A higher average score need not imply more complete repairs. [SREGym](https://arxiv.org/abs/2605.07161v2), §2.5, instead distinguishes a model-judged diagnosis from problem-specific checks of recovery.

### 3. Repeatability

[Barros](https://doi.org/10.5281/zenodo.25140310) crossed three quantized 3–4B models, ten faults, three permission settings and five seeds. The agents resolved 16 of 450 episodes. Those episodes cover ten distinct faults, not 450 independent scenarios. ITBench likewise pairs settings with and without traces and runs each ten times per model.

SREGym reports three runs per problem. For STRATUS with Sonnet 4.6, joint diagnosis and mitigation success fell from 54.8% without noise to 40.2% with noise (Table 3). This measures sensitivity to changed conditions. SWEOps-Bench uses one run per task and configuration, so it cannot establish consistency on repeated attempts. A retry within a single incident is also different from restarting the experiment on a clean cluster.

### 4. Cost

On the 13 AIOpsLab mitigation problems in [STRATUS](https://arxiv.org/abs/2506.02009v2), Table 2a, the GPT-4o configuration achieved 69.2% versus 46.2% for AOL-agent. Mean time rose from 223.3 to 811.9 seconds and reported cost from USD 0.206 to 0.877. This comparison changes the execution strategy and the number of actions.

The original [AIOpsLab evaluation](https://proceedings.mlsys.org/paper_files/paper/2025/hash/d1f9e4a9f109b6e8b75ed362736f22ec-Abstract-Conference.html), Table 4d, reports 54.55% at 216.41 seconds for Flash versus 36.36% at 67.18 seconds for ReAct. These results use a different task selection. SREGym includes timeouts at 1,800 seconds in its means. Neither API charges nor runtime alone measures the cost of local training and inference.

### Supporting comparisons

The clearest disagreement concerns skills. [SkillsBench](https://arxiv.org/abs/2602.12670v4), Table 2, reports a 16.6 percentage point increase in binary task pass rate. [SWE-Skills-Bench](https://arxiv.org/abs/2603.15401v2), Table 2, reports a 0.34 point increase in the mean fraction of checks passed. The former averages across 87 tasks and 18 configurations. The latter pairs individual skills with software requirements. The difference is not a replication failure on a common outcome.

[RAG-Repair](https://arxiv.org/abs/2510.17874v1), Table 1, finds opposite effects on command execution for two 8B models: +7 points for Llama and −17 for Granite. [KARMA](https://aclanthology.org/2026.emnlp-demos.55/), Table 1b, compares prompt structure across stateful workflows. [EffectWorld](https://arxiv.org/abs/2610.35981v1), Table 6, finds that supervised tuning improves Qwen3-4B on held-out simulated tasks while non-live BFCL accuracy declines. None establishes the effect of these interventions on live incident recovery.

Two further methodological papers in the [preliminary collection](candidates.md) (excluded at screening because they do not evaluate live Kubernetes repair, and kept in [literature.bib](literature.bib) rather than [review.bib](review.bib)) directly inform interpretation of the thesis results: [Small Models Struggle to Learn from Strong Reasoners](https://arxiv.org/abs/2502.12143v3) (`li2025`) documents why distilling long reasoning traces from larger teachers often fails to transfer cleanly to small students (≤3B), and [AI Agents That Matter](https://arxiv.org/abs/2407.01502v1) (`kapoor2024`) motivates joint accuracy-cost Pareto analysis and strict held-out evaluation to avoid benchmark-specific shortcuts.

## Scope of the research gap

The reviewed work already covers small local operators, retrieval controls, repeated runs and regression checks. The narrower comparison still missing **in these nine repair studies** is a common set of local checkpoints and faults across baseline, prompt, skill, retrieval, fine-tuning and harness conditions, with complete recovery, partial credit, repeatability and cost reported together. This is a claim about the reviewed sample, not a priority claim.

Seven of the nine repair studies entered through the preliminary collection alone. Restricting the synthesis to the new searches leaves AIOpsLab and Agent-MIRUPD, neither a comparison of small local models across all conditions. The evidence on local models therefore depends heavily on supplementary discovery.

## Limitations and outstanding records

The protocol was reconstructed during the review, not preregistered. One AI-assisted pass screened the records and extracted selected passages; no independent human screening or agreement measurement has taken place. Relevance limits, unavailable publisher searches, English queries and older web searches with incomplete rankings constrain recall. Full-text assessment here means checking relevant sections and tables, not reproducing the experiments.

Eight records need follow-up. The closest are [OperAID](https://doi.org/10.1109/netsoft70012.2026.11603505), [the retry and reflection study](https://doi.org/10.1109/access.2026.3743626), [VeriOps-Agent](https://doi.org/10.1109/icipai70034.2026.11605740) and [RunbookFX](https://doi.org/10.1145/3828675). Filter the register on `pending` for all eight, including the possible thesis/article overlap. Their results are not used in this synthesis. Researcher verification is needed before adopting the selection or citing these findings in the thesis.

## Zotero

Import **one** of the following through **File → Import → A file**. Choose a new collection. Each record includes a note with the result, limitation and source location. Filter on `SLR: direct`, `SLR: boundary` or `SLR: context`.

- [review.bib](review.bib) contains the 15 annotated references and online PDF links.
- For offline use, run `python3 download.py --review` here with Python 3.10 or newer. Import `papers/review-local.bib` with **Copy files to the Zotero storage folder**. Keep it beside the 15 PDFs until import finishes. The command checks the reviewed SHA-256 hashes before writing the local import.

The [preliminary bibliography](literature.bib) overlaps the review by 13 papers. It is not a second import step. Downloaded papers and the local import stay outside Git. Neither bibliography changes the thesis citations.
