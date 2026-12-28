# Language model agents for Kubernetes incident repair

Bounded systematic literature review, 28 December 2026. Working draft for researcher verification.

**What changes when an agent has to restore a service rather than propose a fix?** In one live cluster study, independent checks contradicted 72 of 80 claims of success. In another, an agent detected 90.9% of faulty states but achieved verified recovery on 52.7% of tasks. The two studies tested different models and faults. Both show why the endpoint matters. [Barros, Tables III–IV](https://doi.org/10.5281/zenodo.25140310) · [SWEOps-Bench, Tables 3–4](https://arxiv.org/abs/2611.06099v1)

The [reading collection](review.bib) contains **nine repair studies**, one study of action selection and five supporting comparisons. The [extraction table](search-results/extraction.csv) gives the model, comparator, sample, result, repetitions, limitation and PDF location for each finding.

## Questions

The review follows the four [thesis questions](../../research-design.md#research-questions). It asks which adaptation comparisons have been made on running systems, what counted as complete or partial repair, whether repeated runs agreed, and what success cost in time, actions or computation.

## Method

The [search log](search-log.md) records two searches across four sources and a narrower title check. The [preliminary collection](candidates.md) supplied additional records from web searches, citation tracing and direct lookups. These are separate discovery routes. The review did not retrospectively attribute the preliminary papers to the new queries.

**Eligibility.** English or Polish reports from 2022 through the search date qualified for the repair synthesis if they compared models, interventions or operating conditions, involved an LLM agent acting on a running Kubernetes or Kubernetes-hosted service, and measured mitigation after an action. Reported alert clearance qualifies as a proxy, not as proof of service recovery. Preprints and technical reports were eligible. Publication status alone did not determine quality.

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

### 1. Adaptation and repair

The closest controlled retrieval comparison is [agent-breakage](https://arxiv.org/abs/2605.23058v1), §5.4. With 20 runs per arm on each of three faults, retrieval raised the mean composite score from 0.762 to 0.801. The pooled difference was not statistically significant. The readiness-probe scenario went in the opposite direction. The retrieved material consisted of prior incidents, whereas the thesis uses product documentation.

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
