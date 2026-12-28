# Preliminary literature collection

This catalogue predates the [systematic review](README.md). The [screening register](search-results/screening.csv) identifies these records as L01-L55, in bibliography order. A paper can be useful background without meeting the review's criteria.

## Search methodology

The structured search on 28 December 2026 began with the [project sources](../../sources.md) and the [experimental design](../../research-design.md). Web searches and references to and from KubeLLM supplied most of the candidates. Six further searches in OpenAlex and Crossref checked how much of the existing collection each index returned. The [search log](search-log.md) records the queries, results and overlaps.

## Inclusion and exclusion criteria

Screening used titles, abstracts and bibliographic records. The collection includes empirical studies of incident response and small tool-using models, comparisons of adaptation methods, and primary sources for the evaluation and inference techniques used in the experiments. General surveys, software repositories and duplicate versions were excluded. Records were compared by DOI, arXiv identifier and title.

## Candidate publications

The 55 summaries report the authors' findings at the abstract-screening stage. Years refer to publication or first arXiv submission. Each citation key identifies a record in the [BibTeX file](literature.bib).

### Original reading proposal

This earlier proposal mixed background references and incident studies. For the smaller, annotated collection, use [review.bib](review.bib) instead.

| Topic                         | Papers                                                                                                                                                                                      |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Kubernetes repair and retries | [KubeLLM](https://doi.org/10.1109/cloud-summit64795.2025.00024), [Self-reflection](https://doi.org/10.1109/access.2026.3743626), [Repairing tool calls](https://arxiv.org/abs/2510.17874v1) |
| Prompting and interaction     | [ReAct](https://arxiv.org/abs/2210.03629v3), [Few-shot learners](https://arxiv.org/abs/2005.14165v4)                                                                                        |
| Procedural skills             | [SkillsBench](https://arxiv.org/abs/2602.12670v4), [SWE-Skills-Bench](https://arxiv.org/abs/2603.15401v2)                                                                                   |
| Retrieval and fine-tuning     | [RAG](https://arxiv.org/abs/2005.11401v4), [LoRA](https://arxiv.org/abs/2106.09685v2)                                                                                                       |
| Tool interfaces               | [SWE-agent](https://arxiv.org/abs/2405.15793v3)                                                                                                                                             |
| Cost and uncertainty          | [AI Agents That Matter](https://arxiv.org/abs/2407.01502v1), [Evaluation uncertainty](https://arxiv.org/abs/2410.03492v2)                                                                   |

### Kubernetes diagnosis and repair

- [LLM-Based Multi-Agent Framework for Troubleshooting Distributed Systems](https://doi.org/10.1109/cloud-summit64795.2025.00024) (2025). `dejesus2025` · [seed](search-log.md#citation-tracing)

  KubeLLM combines shell access, retrieval and several cooperating agents. On KubeLLMBench, cooperation generally raised mean accuracy. Self-evaluation reduced the number of tasks on which every attempt failed, at the cost of longer runs.

- [Evaluating Self-Reflective LLM Agents for Autonomous Kubernetes Troubleshooting](https://doi.org/10.1109/access.2026.3743626) (2026). `suerkan2026` · [C1](search-log.md#citation-tracing)

  Across 1,500 Kubernetes runs, a second attempt raised success from 38.6% to 68.4%. Adding Reflexion raised it to 69.2%. With evaluator feedback held constant, reflection did not outperform feedback alone.

- [Repairing Tool Calls Using Post-tool Execution Reflection and RAG](https://arxiv.org/abs/2510.17874v1) (2025). `tsay2025` · [Q17](search-log.md#web-searches)

  After a failed `kubectl` call, the model retrieved documentation and revised the command. Execution rates improved for 55% of the models. The study scored command execution and answers to queries, not service recovery.

- [Do Kubernetes-Native Guardrails Contain Small LLM Operators? Measuring Harm and Resolution Cost of RBAC and Admission Policies for kubectl Agents](https://doi.org/10.5281/zenodo.25140310) (2026). `barros2026` · [C1](search-log.md#citation-tracing)

  Three small quantized models resolved 3.6% of 450 incidents on a live k3s cluster under varying permissions. Independent checks contradicted 72 of their 80 claims of success.

- [SWEOps-Bench: Evaluating Agents for End-to-End Resolution of Software-Induced Cloud Incidents](https://arxiv.org/abs/2611.06099v1) (2026). `chen2026` · [Q1](search-log.md#web-searches)

  SWEOps-Bench replays 55 Kubernetes operator defects and deploys proposed fixes. Across six configurations, agents detected 72.7–90.9% of faults but restored the affected function in only 14.5–52.7% of cases.

- [Can LLMs Really Recover Microservice Failures? A Recovery-Aware Evaluation of Diagnosis-to-Action Reasoning](https://arxiv.org/abs/2607.04623v1) (2026). `qi2026` · [Q27](search-log.md#web-searches)

  On 302 incidents, the strongest retrieval-augmented models located the faulty service in 91.4–99.7% of cases. Only 36.8–60.3% of their recovery plans were valid. R2Act scores plans rather than live recovery.

- [SREGym: A Live Benchmark for AI SRE Agents with High-Fidelity Failure Scenarios](https://arxiv.org/abs/2605.07161v2) (2026). `clark2026` · [Q27](search-log.md#web-searches)

  SREGym injects faults and background noise into live systems in 90 scenarios, some with concurrent failures. End-to-end performance varied by up to 40% across failure types.

- [Kubernetes Misconfigurations in the Wild: Taxonomy, Evolution, and Automated Repair with Large Language Models](https://arxiv.org/abs/2609.27030v1) (2026). `ghorab2026` · [Q1](search-log.md#web-searches)

  Schema checks raised reported correction accuracy for Kubernetes security misconfigurations from 89.06% for the best standalone model to 98.50%. The tests assess configuration correctness.

- [MetaKube: An Experience-Aware LLM Framework for Kubernetes Failure Diagnosis](https://arxiv.org/abs/2603.23580v1) (2026). `sun2026` · [Q2](search-log.md#web-searches)

  MetaKube combines incident history, reasoning strategy selection and domain training for an 8B model. Across 1,873 scenarios the diagnosis score rose from 50.9 to 90.5 points. The experiment does not isolate the contribution of training.

- [A measurement substrate for agentic Kubernetes operations: Methodology and a case study in retrieval-compounding falsification](https://arxiv.org/abs/2605.23058v1) (2026). `odmark2026` · [F3](search-log.md#web-searches)

  Retrieving earlier postmortems raised the mean composite score by 0.039. The pooled difference was not statistically significant (60 runs per arm). The authors also identified selection bias and an indexing fault that distorted earlier estimates.

- [Karma: A Composable Framework for Evaluating LLM Agents on Stateful Kubernetes Operations](https://aclanthology.org/2026.emnlp-demos.55/) (2026). `ouyang2026` · [F3](search-log.md#web-searches)

  KARMA preserves cluster state across tasks. Each task has a deterministic check; a separate regression sweep uses a model judge to assess conflicts between stages.

### Small language models

- [Small Models, Big Tasks: An Exploratory Empirical Study on Small Language Models for Function Calling](https://arxiv.org/abs/2504.19277v1) (2025). `kavathekar2025` · [Q3](search-log.md#web-searches)

  Fine-tuning outperformed zero-shot and example-based prompting on function calls. Small models still produced calls that violated the required output format.

- [TinyAgent: Function Calling at the Edge](https://arxiv.org/abs/2409.00608v3) (2024). `erdogan2024` · [Q3](search-log.md#web-searches)

  TinyAgent combines fine-tuning, tool retrieval and quantization in a local desktop assistant. Its small models matched or exceeded larger models on the reported function-calling tasks.

- [TinyLLM: Evaluation and Optimization of Small Language Models for Agentic Tasks on Edge Devices](https://arxiv.org/abs/2511.22138v1) (2025). `haque2025` · [Q3](search-log.md#web-searches)

  On single-turn and multi-turn function calls, models with 1–3 billion parameters outperformed smaller models. Combined training methods reached 55.62% multi-turn accuracy.

- [Small agents should know what their tools do](https://arxiv.org/abs/2610.35981v1) (2026). `kovalenko2026` · [Q24](search-log.md#web-searches)

  EffectWorld checks traces against descriptions of what tools read and change. Training on verified examples raised Qwen3-4B success from 52% to 81% on held-out task types with distractor tools. Gains were smaller on an external benchmark.

### Agent architectures and tool use

- [ReAct: Synergizing Reasoning and Acting in Language Models](https://arxiv.org/abs/2210.03629v3) (2022). `yao2022` · [Q5](search-log.md#web-searches)

  ReAct alternates reasoning, actions and observations. It outperformed imitation and reinforcement learning baselines in ALFWorld and WebShop.

- [AgentBench: Evaluating LLMs as Agents](https://arxiv.org/abs/2308.03688v3) (2023). `liu2023agentbench` · [seed](search-log.md#citation-tracing)

  AgentBench tests eight interactive environments. Common failures involved planning over several steps, decision-making and following instructions.

- [ITBench: Evaluating AI Agents across Diverse Real-World IT Automation Tasks](https://proceedings.mlr.press/v267/jha25a.html) (2025). `jha2025` · [Q22](search-log.md#web-searches)

  ITBench covers 102 scenarios in site reliability, compliance and security, and financial operations. Agents resolved 11.4% of the site reliability scenarios.

- [AIOpsLab: A Holistic Framework to Evaluate AI Agents for Enabling Autonomous Clouds](https://proceedings.mlsys.org/paper_files/paper/2025/hash/d1f9e4a9f109b6e8b75ed362736f22ec-Abstract-Conference.html) (2025). `chen2025aiopslab` · [Q26](search-log.md#web-searches)

  AIOpsLab generates workloads and injects faults into running applications. It scores detection, localization, root-cause analysis and mitigation separately and logs time, interactions and tokens.

- [STRATUS: A Multi-agent System for Autonomous Reliability Engineering of Modern Clouds](https://arxiv.org/abs/2506.02009v2) (2025). `chen2025` · [Q13](search-log.md#web-searches)

  STRATUS coordinates specialist agents and checks for regressions after mitigation. Across the models tested on AIOpsLab and ITBench, it achieved at least 1.5 times the mitigation success of the comparison agents.

### Adaptation methods

#### Prompting

- [Language Models are Few-Shot Learners](https://arxiv.org/abs/2005.14165v4) (2020). `brown2020` · [Q14](search-log.md#web-searches)

  GPT-3 performed language tasks from instructions and examples without weight updates. Few-shot performance varied substantially across datasets.

- [Chain-of-Thought Prompting Elicits Reasoning in Large Language Models](https://arxiv.org/abs/2201.11903v6) (2022). `wei2022` · [Q5](search-log.md#web-searches)

  Examples that included intermediate reasoning improved large models' performance on arithmetic, commonsense and symbolic tasks.

- [How Many Data Points is a Prompt Worth?](https://arxiv.org/abs/2103.08493v2) (2021). `scao2021` · [Q4](search-log.md#web-searches)

  Under matched data budgets, prompting during fine-tuning yielded gains equivalent to hundreds of labelled examples on average. Both the prompted model and the classification baseline underwent training.

#### Procedural skills

- [SkillsBench: Benchmarking How Well Agent Skills Work Across Diverse Tasks](https://arxiv.org/abs/2602.12670v4) (2026). `li2026` · [Q6](search-log.md#web-searches)

  SkillsBench evaluates 87 tasks with deterministic checks. Across 18 model and harness combinations, curated procedures raised average pass rates from 33.9% to 50.5%. Focused bundles outperformed larger ones.

- [SWE-Skills-Bench: Do Agent Skills Actually Help in Real-World Software Engineering?](https://arxiv.org/abs/2603.15401v2) (2026). `han2026` · [Q6](search-log.md#web-searches)

  Of 98 software engineering skills tested individually, 92 had no statistically significant effect. Some procedures supplied missing steps; others displaced explicit instructions.

- [RunbookFX: Type- and Effect-Safe LLM Synthesis for Executable Incident Diagnosis and Mitigation](https://doi.org/10.1145/3828675) (2026). `xiao2026` · [C1](search-log.md#citation-tracing)

  RunbookFX checks permissions, risk and rollback before accepting generated programs. It achieved 38% mitigation success on ITBench, 3.3 times the rate of the benchmark's official agent.

#### Retrieval

- [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://arxiv.org/abs/2005.11401v4) (2020). `lewis2020` · [Q8](search-log.md#web-searches)

  The original RAG architecture retrieves passages as part of generation. It improved open-domain question answering and factuality over a model relying on its weights alone. In the thesis, the agent decides when to search.

- [Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods](https://doi.org/10.1145/1571941.1572114) (2009). `cormack2009` · [Q23](search-log.md#web-searches)

  Reciprocal rank fusion rewards documents ranked highly in one or more lists. In the reported retrieval experiments it outperformed individual systems and Condorcet fusion.

- [Fine-Tuning or Retrieval? Comparing Knowledge Injection in LLMs](https://arxiv.org/abs/2312.05934v3) (2023). `ovadia2023` · [Q8](search-log.md#web-searches)

  Retrieval outperformed unsupervised fine-tuning for facts both seen and unseen during pretraining. Repeated variations of a fact improved learning.

- [RAG vs Fine-tuning: Pipelines, Tradeoffs, and a Case Study on Agriculture](https://arxiv.org/abs/2401.08406v3) (2024). `balaguer2024` · [Q4](search-log.md#web-searches)

  On agricultural questions requiring regional knowledge, fine-tuning added over six percentage points of accuracy. Retrieval added a further five points.

- [The Probabilistic Relevance Framework: BM25 and Beyond](https://doi.org/10.1561/1500000019) (2009). `robertson2009` · [D1](search-log.md#direct-lookups)

  Robertson and Zaragoza derive BM25 and its field-aware extension BM25F from probabilistic retrieval models. BM25 supplies the lexical ranking in the thesis retrieval system.

- [EmbeddingGemma: Powerful and Lightweight Text Representations](https://arxiv.org/abs/2509.20354v3) (2025). `vera2025` · [D2](search-log.md#direct-lookups)

  EmbeddingGemma is a 300M-parameter model for dense retrieval. The evaluation covers multilingual text, English and code, including the effects of quantization and shorter embeddings.

#### Fine-tuning

- [LoRA: Low-Rank Adaptation of Large Language Models](https://arxiv.org/abs/2106.09685v2) (2021). `hu2021` · [seed](search-log.md#citation-tracing)

  LoRA freezes the original weights and learns low-rank updates to selected layers. It matched or exceeded full fine-tuning on several tasks with fewer trainable parameters.

- [QLoRA: Efficient Finetuning of Quantized LLMs](https://arxiv.org/abs/2305.14314v1) (2023). `dettmers2023` · [Q9](search-log.md#web-searches)

  QLoRA trains adapters through a frozen four-bit model. The authors fine-tuned a 65B model on one 48 GB GPU while retaining the performance of their 16-bit baseline.

- [Small Language Models Fine-Tuning to Enable Intent-Driven Management of Kubernetes Resources](https://doi.org/10.1109/access.2026.3732477) (2026). `brodimas2026` · [C1](search-log.md#citation-tracing)

  Across six small model architectures, the study compares fine-tuning methods for translating requests into Kubernetes commands. Fine-tuned Qwen3-0.6B completed 87% of tasks on a live cluster, compared with 94% for a commercial model.

- [AgentTuning: Enabling Generalized Agent Abilities for LLMs](https://aclanthology.org/2024.findings-acl.181/) (2024). `zeng2024` · [F2](search-log.md#web-searches)

  AgentTuning mixes interaction trajectories with general instructions when training Llama 2. The authors report gains on unfamiliar agent tasks without a loss of general ability.

- [FireAct: Toward Language Agent Fine-tuning](https://arxiv.org/abs/2310.05915v1) (2023). `chen2023` · [F2](search-log.md#web-searches)

  FireAct trains agents on trajectories from multiple tasks and prompting strategies. More varied examples improved search-based question answering.

- [Small Models Struggle to Learn from Strong Reasoners](https://arxiv.org/abs/2502.12143v3) (2025). `li2025` · [D3](search-log.md#direct-lookups)

  For models with at most 3B parameters, longer reasoning traces and larger teachers did not consistently help. The authors also tested mixtures of simple and complex explanations.

#### Harness design and feedback

- [SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering](https://arxiv.org/abs/2405.15793v3) (2024). `yang2024` · [Q7](search-log.md#web-searches)

  SWE-agent gives models commands for repository navigation, editing and testing. It resolved 12.5% of SWE-bench tasks on the first attempt. The study varies the interface through which models act.

- [Beyond the Model: Demystifying Harness Effects in Software Engineering Agents](https://arxiv.org/abs/2609.32459v1) (2026). `hu2026` · [Q7](search-log.md#web-searches)

  The study compares two coding harnesses across ten models and three benchmarks. Structured tools and specialist subagents helped most consistently on ProgramBench; context compression sometimes reduced performance.

- [The Interplay of Harness Design and Post-Training in LLM Agents](https://arxiv.org/abs/2606.25447v2) (2026). `kim2026` · [Q7](search-log.md#web-searches)

  Experiments in ALFWorld varied tool descriptions and observations during training. Agents trained with richer interfaces adapted better to changes in tasks and tools.

- [Large Language Models Cannot Self-Correct Reasoning Yet](https://arxiv.org/abs/2310.01798v2) (2023). `huang2023` · [seed](search-log.md#citation-tracing)

  When models revised their reasoning without external evidence, corrections often failed and sometimes made answers worse.

### Evaluation methodology

- [τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains](https://arxiv.org/abs/2406.12045v1) (2024). `yao2024` · [Q10](search-log.md#web-searches)

  τ-bench checks the final database state after a conversation. Its `pass^k` metric requires success in all k trials. In retail, the reported agents scored below 25% on `pass^8`.

- [Towards a Science of AI Agent Reliability](https://arxiv.org/abs/2602.16666v3) (2026). `rabanser2026` · [Q10](search-log.md#web-searches)

  Twelve metrics distinguish consistency, robustness, predictability and safety. Across 15 models and two benchmarks, recent capability gains produced only small improvements in reliability.

- [AI Agents That Matter](https://arxiv.org/abs/2407.01502v1) (2024). `kapoor2024` · [Q18](search-log.md#web-searches)

  Simpler agents sometimes matched more expensive designs. The study examines cost alongside accuracy and shows how benchmark-specific shortcuts can inflate scores.

- [Towards Reproducible LLM Evaluation: Quantifying Uncertainty in LLM Benchmark Scores](https://arxiv.org/abs/2410.03492v2) (2024). `blackwell2024` · [seed](search-log.md#citation-tracing)

  Repeated spatial reasoning tests quantify how stochastic responses affect mean scores and prediction intervals. The paper proposes an uncertainty estimate for settings where repetitions are expensive.

- [Measuring confidence intervals for the machine translation evaluation metrics](https://aclanthology.org/2004.tmi-1.9/) (2004). `zhang2004` · [F1](search-log.md#web-searches)

  Zhang and Vogel resample shared test items to estimate confidence intervals for differences between translation systems. They examine how test-set size and the number of reference translations affect uncertainty.

- [The Hitchhiker's Guide to Testing Statistical Significance in Natural Language Processing](https://aclanthology.org/P18-1128/) (2018). `dror2018` · [F1](search-log.md#web-searches)

  Dror and colleagues relate the choice of statistical test to the task, evaluation measure and experimental design, including whether the observations are paired.

### Model architecture and inference

- [Attention Is All You Need](https://arxiv.org/abs/1706.03762v7) (2017). `vaswani2017` · [seed](search-log.md#citation-tracing)

  The Transformer replaces recurrence and convolution with attention. Its translation experiments demonstrated improved performance and greater parallelism during training.

- [Understanding and Overcoming the Challenges of Efficient Transformer Quantization](https://arxiv.org/abs/2109.12948v1) (2021). `bondarenko2021` · [Q11](search-log.md#web-searches)

  Activation outliers complicate Transformer quantization. In BERT experiments on GLUE, low-precision weights and embeddings reduced memory use with limited accuracy loss.

- [LLM-QAT: Data-Free Quantization Aware Training for Large Language Models](https://arxiv.org/abs/2305.17888v1) (2023). `liu2023qat` · [Q15](search-log.md#web-searches)

  LLM-QAT uses model-generated data for quantization-aware training without the original corpus. It improved on training-free quantization of LLaMA models at low bit widths and also covered the key-value cache.

- [Better & Faster Large Language Models via Multi-token Prediction](https://arxiv.org/abs/2404.19737v1) (2024). `gloeckle2024` · [Q11](search-log.md#web-searches)

  Several prediction heads forecast upcoming tokens from a shared representation. The 13B models solved more coding problems than next-token baselines. Four-token prediction accelerated inference by up to a factor of three.

- [Fast Inference from Transformers via Speculative Decoding](https://arxiv.org/abs/2211.17192v2) (2022). `leviathan2022` · [Q25](search-log.md#web-searches)

  A cheaper model proposes tokens for parallel verification by the target model. Speculative decoding preserved the target distribution and accelerated T5-XXL inference by a factor of two to three without retraining.

- [Gemma 4 Technical Report](https://arxiv.org/abs/2607.02770v2) (2026). `gemmateam2026` · [D4](search-log.md#direct-lookups)

  The Gemma 4 technical report describes the model architectures, reasoning modes and inference optimizations relevant to E2B and E4B.

- [Gated Delta Networks: Improving Mamba2 with Delta Rule](https://arxiv.org/abs/2412.06464v3) (2024). `yang2024delta` · [D5](search-log.md#direct-lookups)

  Gated DeltaNet combines a gate that clears memory with a delta rule that updates selected information. The mechanism underlies linear-attention layers in Qwen3.5.

## Limitations

The early web search preserved selected papers rather than complete rankings. Citation tracing centred on KubeLLM, and the expanded index searches covered at most 20 records per query. These limits preclude a complete count of exclusions or a claim that no other study compares all six conditions. Preprints may have later published versions.

## Bibliography

The [candidate bibliography](literature.bib) is separate from the thesis references. In Zotero, choose **File → Import → A file**. To download papers with Python 3.10 or later, run either command from this directory:

```sh
python3 download.py dejesus2025 tsay2025
python3 download.py --all
```

The [downloader](download.py) skips existing files in `papers/`. It prints the source URL for failed downloads, continues and returns a nonzero exit code if any failed. During screening, 52 PDFs were retrieved. IEEE and ACM declined automated requests for `suerkan2026`, `brodimas2026` and `xiao2026`.
