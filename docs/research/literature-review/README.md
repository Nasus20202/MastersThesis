# Literature search for local language models and Kubernetes repair

## Summary

The search identified **55 candidates** for reading. The most useful first comparison is between work that grades a command, work that checks recovery, and work that measures repeatability. Those outcomes answer different questions.

**Suggested first reading set** (12 papers, marked ★ below). Start with KubeLLM, the self-reflection study and the study of failed `kubectl` calls. Then check one or two sources for each adaptation method and the cost and uncertainty measures. Selection is pending researcher approval. No paper has been added to the thesis bibliography from this search.

## Question

Which studies directly compare ways to adapt small local models for Kubernetes repair, and which explain the mechanisms or evaluation measures used in the [research design](../../research-design.md)?

## Method

On 2026-12-28, the search started from the [project sources](../../sources.md#research-method-sources) and the frozen research questions. Six starting papers, 34 papers from [27 web queries](search-log.md#web-queries) and four from [KubeLLM citation tracing](search-log.md#starting-papers-and-citations) formed the first 44 candidates. [Follow-up searches](search-log.md#follow-up-web-searches) added six papers and [direct lookups](search-log.md#direct-lookups) added five. Each entry links back to its source.

Screening used titles, abstracts and bibliographic records. A candidate had to address incident repair, small tool-using models, a method in the comparison, or a specific measurement or inference technique. Direct comparisons and studies reporting limitations were prioritized. General surveys, software repositories and duplicate versions were left out. Papers were grouped by their main use and deduplicated by title, DOI or arXiv identifier.

### Searching across indexes

To check coverage, we ran six queries in both **OpenAlex and Crossref**. Follow a topic to compare the first five results from each index side by side. A result here does not automatically qualify for the bibliography. For example, FireAct was already found through [F2](search-log.md#f2).

| Topic and results                                                 | Exact query                                                                          | Example hit                                                      |
| ----------------------------------------------------------------- | ------------------------------------------------------------------------------------ | ---------------------------------------------------------------- |
| [Kubernetes agents](search-log.md#s1-kubernetes-agents)           | `Kubernetes LLM agents troubleshooting incident remediation benchmark evaluation`    | OperAID (Crossref, 2)                                            |
| [Adaptation methods](search-log.md#s2-adaptation-methods)         | `LLM agents prompting skills retrieval fine-tuning harness comparative evaluation`   | Prompt Engineering or Fine-Tuning (OpenAlex, 1)                  |
| [Small local models](search-log.md#s3-small-local-models)         | `small language models local deployment agent tool calling reasoning`                | Small Language Models are the Future of Agentic AI (OpenAlex, 2) |
| [Agent training](search-log.md#s4-agent-training)                 | `language agent fine-tuning successful trajectories knowledge distillation`          | FireAct (OpenAlex, 1)                                            |
| [Evaluation methodology](search-log.md#s5-evaluation-methodology) | `LLM agent reliability repeated evaluation partial success bootstrap cost`           | Trajectory Instability in LLM-Based Agents (Crossref, 2)         |
| [Inference efficiency](search-log.md#s6-inference-efficiency)     | `language model quantization speculative decoding multi-token prediction efficiency` | QSpec (OpenAlex, 1)                                              |

The [search log](search-log.md) preserves all 60 ranked positions, including duplicates and unrelated results, plus [four follow-up web searches](search-log.md#follow-up-web-searches). The first Kubernetes query rediscovered the self-reflection paper and surfaced [OperAID](https://doi.org/10.1109/netsoft70012.2026.11603505), a particularly close comparison because it verifies repairs on a live cluster.

## Bibliography and PDFs

In Zotero, choose **File → Import → A file** and select [literature.bib](literature.bib). This file contains all candidates, not the thesis references. Each entry below gives the citation key used by [download.py](download.py).

Run either command from this directory with Python 3.10 or later. No packages are required.

```sh
python3 download.py dejesus2025 tsay2025
python3 download.py --all
```

The script saves `papers/<key>.pdf` outside Git and skips existing files. If a publisher declines automated access, the script prints the source link, continues and exits with a nonzero status. A manually obtained copy of the same version can be placed at the same path.

## Results

A star marks a proposed first read. Years refer to publication or first arXiv submission. The summaries are based on abstracts, not full-text reviews. Numbers are the authors' reported results, not independent replications or scores comparable across studies.

### Kubernetes diagnosis and repair

- ★ [LLM-Based Multi-Agent Framework for Troubleshooting Distributed Systems](https://doi.org/10.1109/cloud-summit64795.2025.00024) (2025, [seed](search-log.md#starting-papers-and-citations)). `dejesus2025`

  KubeLLM combines shell access, retrieval and cooperating agents to troubleshoot Kubernetes faults. On KubeLLMBench, multiple agents generally improved average accuracy, while self-evaluation reduced the risk of failing every attempt on a task but took longer. The study separates average success from persistent failures on individual incidents.

- ★ [Evaluating Self-Reflective LLM Agents for Autonomous Kubernetes Troubleshooting](https://doi.org/10.1109/access.2026.3743626) (2026, [C1](search-log.md#starting-papers-and-citations)). `suerkan2026`

  Across 1,500 Kubernetes runs, allowing a second attempt raised success from 38.6% to 68.4%; adding Reflexion raised it to 69.2%. In follow-up tests with the same evaluator feedback, reflection did not outperform feedback alone. A retry, new evidence and self-reflection are distinct interventions.

- ★ [Repairing Tool Calls Using Post-tool Execution Reflection and RAG](https://arxiv.org/abs/2510.17874v1) (2025, [Q17](search-log.md#q17)). `tsay2025`

  The authors retrieve documentation after a failed `kubectl` call and ask the model to revise the command. They report better execution rates for 55% of the models and more correct answers on average. A command that runs and answers the query does not necessarily restore a service.

- [Do Kubernetes-Native Guardrails Contain Small LLM Operators? Measuring Harm and Resolution Cost of RBAC and Admission Policies for kubectl Agents](https://doi.org/10.5281/zenodo.25140310) (2026, [C1](search-log.md#starting-papers-and-citations)). `barros2026`

  Three small quantized models attempted repairs on a live k3s cluster under different Kubernetes permissions. Across 450 episodes, they resolved 3.6% of incidents; 72 of 80 claims of success were false. Audit logs and independent state checks reveal failures that final messages hide.

- [SWEOps-Bench: Evaluating Agents for End-to-End Resolution of Software-Induced Cloud Incidents](https://arxiv.org/abs/2611.06099v1) (2026, [Q1](search-log.md#q1)). `chen2026`

  SWEOps-Bench recreates 55 historical Kubernetes operator defects and deploys agents' proposed changes. Across six configurations, agents detected 72.7–90.9% of faults but achieved verified recovery in only 14.5–52.7% of cases. Some apparent fixes cleared symptoms without restoring the affected function.

- [Can LLMs Really Recover Microservice Failures? A Recovery-Aware Evaluation of Diagnosis-to-Action Reasoning](https://arxiv.org/abs/2607.04623v1) (2026, [Q27](search-log.md#q27)). `qi2026`

  R2Act tests whether agents select valid recovery actions for 302 Kubernetes incidents. The strongest retrieval-augmented models identified the faulty service in 91.4–99.7% of cases but chose valid recovery plans in only 36.8–60.3%. These figures measure plan validity, not successful recovery on a live cluster.

- [SREGym: A Live Benchmark for AI SRE Agents with High-Fidelity Failure Scenarios](https://arxiv.org/abs/2605.07161v2) (2026, [Q27](search-log.md#q27)). `clark2026`

  SREGym injects faults and background noise into live systems across 90 scenarios, including cases where several failures occur together. The authors report differences of up to 40% in end-to-end performance across failure types. A single average can therefore hide which kinds of incidents an agent struggles to repair.

- [Kubernetes Misconfigurations in the Wild: Taxonomy, Evolution, and Automated Repair with Large Language Models](https://arxiv.org/abs/2609.27030v1) (2026, [Q1](search-log.md#q1)). `ghorab2026`

  The authors classify Kubernetes security misconfigurations and test model-generated corrections with increasing amounts of context. Adding schema checks raised reported correction accuracy from 89.06% for the best standalone model to 98.50%. This tests configuration correctness rather than live service recovery.

- [MetaKube: An Experience-Aware LLM Framework for Kubernetes Failure Diagnosis](https://arxiv.org/abs/2603.23580v1) (2026, [Q2](search-log.md#q2)). `sun2026`

  MetaKube combines past incidents, a choice of reasoning strategies and domain-specific training for an 8B model. Across 1,873 scenarios, the authors report a diagnosis score increase from 50.9 to 90.5 points. The combined result neither isolates fine-tuning nor measures verified repairs.

- [A measurement substrate for agentic Kubernetes operations: Methodology and a case study in retrieval-compounding falsification](https://arxiv.org/abs/2605.23058v1) (2026, [F3](search-log.md#f3)). `odmark2026`

  The authors test whether retrieving earlier postmortems improves Kubernetes operations. They report a pooled gain of 3.9 percentage points that was not statistically significant at 60 observations. Their account of selection bias and a retrieval index fault makes this a useful check on how we interpret small differences between conditions.

- [Karma: A Composable Framework for Evaluating LLM Agents on Stateful Kubernetes Operations](https://aclanthology.org/2026.emnlp-demos.55/) (2026, [F3](search-log.md#f3)). `ouyang2026`

  KARMA chains operational tasks while preserving cluster state. Each case has a deterministic check, but the cross-stage regression sweep also uses a model judge. This distinction matters when comparing verification methods with our deterministic repair criteria.

### Small and locally deployed agents

- [Small Models, Big Tasks: An Exploratory Empirical Study on Small Language Models for Function Calling](https://arxiv.org/abs/2504.19277v1) (2025, [Q3](search-log.md#q3)). `kavathekar2025`

  The authors compare zero-shot prompting, examples and fine-tuning for small models generating function calls. Fine-tuning performed best, but models still struggled to follow the output format. Such failures can prevent a valid repair idea from reaching a tool.

- [TinyAgent: Function Calling at the Edge](https://arxiv.org/abs/2409.00608v3) (2024, [Q3](search-log.md#q3)). `erdogan2024`

  TinyAgent combines fine-tuning, tool retrieval and quantization to run a desktop assistant locally. Its small models matched or exceeded larger models on the authors' function-calling tasks. Because the system changes several components together, the result does not isolate retrieval.

- [TinyLLM: Evaluation and Optimization of Small Language Models for Agentic Tasks on Edge Devices](https://arxiv.org/abs/2511.22138v1) (2025, [Q3](search-log.md#q3)). `haque2025`

  TinyLLM compares training strategies and model sizes on single-turn and multi-turn function calls. Models with 1–3 billion parameters outperformed those below one billion, and the authors report up to 55.62% multi-turn accuracy with combined training methods. This distinguishes tool use over several turns from isolated calls.

- [Small agents should know what their tools do](https://arxiv.org/abs/2610.35981v1) (2026, [Q24](search-log.md#q24)). `kovalenko2026`

  EffectWorld describes what each tool reads and changes, then checks execution traces for unsafe or redundant actions. Training on verified examples raised Qwen3-4B success from 52% to 81% on held-out task types with distractor tools. Gains were smaller on an external multi-turn benchmark, making transfer a separate question.

### Baseline agents and tool use

- ★ [ReAct: Synergizing Reasoning and Acting in Language Models](https://arxiv.org/abs/2210.03629v3) (2022, [Q5](search-log.md#q5)). `yao2022`

  ReAct interleaves reasoning, actions and observations so that the next step can respond to new evidence. It improved success over imitation and reinforcement learning baselines in ALFWorld and WebShop. This is a precedent for the agent loop, not evidence about Kubernetes repairs.

- [AgentBench: Evaluating LLMs as Agents](https://arxiv.org/abs/2308.03688v3) (2023, [seed](search-log.md#starting-papers-and-citations)). `liu2023agentbench`

  AgentBench evaluates models in eight interactive environments rather than scoring only their final text. The authors identify long-term reasoning, decision-making and instruction following as obstacles. These can cause a repair attempt to fail even when individual commands are valid.

- [ITBench: Evaluating AI Agents across Diverse Real-World IT Automation Tasks](https://proceedings.mlr.press/v267/jha25a.html) (2025, [Q22](search-log.md#q22)). `jha2025`

  ITBench provides 102 scenarios across site reliability, compliance and security, and financial operations. The tested agents resolved only 11.4% of the site reliability scenarios. The separate domain results give a more relevant comparison for repair than an aggregate IT score.

- [AIOpsLab: A Holistic Framework to Evaluate AI Agents for Enabling Autonomous Clouds](https://proceedings.mlsys.org/paper_files/paper/2025/hash/d1f9e4a9f109b6e8b75ed362736f22ec-Abstract-Conference.html) (2025, [Q26](search-log.md#q26)). `chen2025aiopslab`

  AIOpsLab deploys cloud applications, generates workloads and injects faults so agents can investigate incidents using live telemetry. It evaluates detection, localization, root-cause analysis and mitigation separately and tracks time, interactions and token use. This makes it possible to compare the cost of finding a fault with the cost of fixing it.

- [STRATUS: A Multi-agent System for Autonomous Reliability Engineering of Modern Clouds](https://arxiv.org/abs/2506.02009v2) (2025, [Q13](search-log.md#q13)). `chen2025`

  STRATUS coordinates specialist agents and checks that attempted mitigations do not introduce regressions. It reported at least 1.5 times the mitigation success of comparison agents across tested models on AIOpsLab and ITBench. The comparison concerns the whole system, not a single verification step.

### Prompting

- ★ [Language Models are Few-Shot Learners](https://arxiv.org/abs/2005.14165v4) (2020, [Q14](search-log.md#q14)). `brown2020`

  The authors give GPT-3 instructions and examples in the prompt without updating its weights. Few-shot performance was strong on several language tasks but varied across datasets. This establishes how examples can specify a task, not how well a small model can execute repairs.

- [Chain-of-Thought Prompting Elicits Reasoning in Large Language Models](https://arxiv.org/abs/2201.11903v6) (2022, [Q5](search-log.md#q5)). `wei2022`

  Worked examples containing intermediate reasoning improved large models' performance on arithmetic, commonsense and symbolic tasks. The experiments show that the form of an example matters, but do not establish the same gains for small models acting on a cluster.

- [How Many Data Points is a Prompt Worth?](https://arxiv.org/abs/2103.08493v2) (2021, [Q4](search-log.md#q4)). `scao2021`

  The authors compare prompted fine-tuning with training a classification head under matched data budgets. On average, the benefit of prompting was equivalent to hundreds of labelled examples, with variation by task. Both approaches involve training, unlike an inference-only prompt comparison.

### Procedural skills

- ★ [SkillsBench: Benchmarking How Well Agent Skills Work Across Diverse Tasks](https://arxiv.org/abs/2602.12670v4) (2026, [Q6](search-log.md#q6)). `li2026`

  SkillsBench pairs 87 tasks with curated procedures and deterministic checks. Across 18 model and harness combinations, skills raised average pass rates from 33.9% to 50.5%, and focused bundles outperformed larger ones. The size of the benefit depended on the configuration.

- ★ [SWE-Skills-Bench: Do Agent Skills Actually Help in Real-World Software Engineering?](https://arxiv.org/abs/2603.15401v2) (2026, [Q6](search-log.md#q6)). `han2026`

  The authors tested 98 software engineering skills with and without access to each skill. For 92, they detected no statistically significant effect; some useful procedures filled omissions, while harmful templates displaced explicit instructions. This contrasts with the average gain in SkillsBench.

- [RunbookFX: Type- and Effect-Safe LLM Synthesis for Executable Incident Diagnosis and Mitigation](https://doi.org/10.1145/3828675) (2026, [C1](search-log.md#starting-papers-and-citations)). `xiao2026`

  RunbookFX turns model proposals into executable programs and checks permissions, risk and rollback before accepting them. The authors report 38% mitigation success on ITBench, 3.3 times that of its official agent. An enforced runbook gives the system more control than instructions the model can ignore.

### Retrieval-augmented generation (RAG)

- ★ [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://arxiv.org/abs/2005.11401v4) (2020, [Q8](search-log.md#q8)). `lewis2020`

  The original RAG models retrieve passages from an external index and condition generation on them. They improved open-domain question answering and produced more factual text than a model relying on its weights alone. Here the agent must choose when and how to search, unlike the integrated retriever in the paper.

- [Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods](https://doi.org/10.1145/1571941.1572114) (2009, [Q23](search-log.md#q23)). `cormack2009`

  Reciprocal rank fusion combines lists by rewarding documents that appear near the top of one or more rankings. In the reported retrieval experiments, the fused ranking outperformed individual systems and Condorcet fusion. This supports combining lexical and semantic results, not a claim about downstream repair success.

- [Fine-Tuning or Retrieval? Comparing Knowledge Injection in LLMs](https://arxiv.org/abs/2312.05934v3) (2023, [Q8](search-log.md#q8)). `ovadia2023`

  The authors compare retrieval with unsupervised fine-tuning for facts both seen and unseen during pretraining. Retrieval consistently performed better, while repeated variations of facts helped learning. The training objective differs from supervised learning on repair trajectories.

- [RAG vs Fine-tuning: Pipelines, Tradeoffs, and a Case Study on Agriculture](https://arxiv.org/abs/2401.08406v3) (2024, [Q4](search-log.md#q4)). `balaguer2024`

  In agricultural question answering, the authors adapt a model to geographically specific knowledge. Fine-tuning added over six percentage points of accuracy and retrieval added another five. This illustrates complementary effects in one domain rather than a general ranking of the methods.

- [The Probabilistic Relevance Framework: BM25 and Beyond](https://doi.org/10.1561/1500000019) (2009, [D1](search-log.md#d1)). `robertson2009`

  Robertson and Zaragoza explain how probabilistic assumptions lead to BM25 and its field-aware extension BM25F. BM25 provides background for the lexical ranking of documentation passages before fusion, not evidence that an agent will act on them correctly.

- [EmbeddingGemma: Powerful and Lightweight Text Representations](https://arxiv.org/abs/2509.20354v3) (2025, [D2](search-log.md#d2)). `vera2025`

  The authors evaluate a 300M-parameter embedding model on multilingual, English and code benchmarks, including weight quantization and shorter embeddings. This describes the dense retriever used here. The benchmarks do not measure the relevance of Kubernetes documentation for a particular incident.

### Fine-tuning

- ★ [LoRA: Low-Rank Adaptation of Large Language Models](https://arxiv.org/abs/2106.09685v2) (2021, [seed](search-log.md#starting-papers-and-citations)). `hu2021`

  LoRA freezes the original weights and learns low-rank updates to selected layers. On the models studied, it matched or exceeded full fine-tuning on several tasks with far fewer trainable parameters. It explains the adapter mechanism but does not determine which repair examples to train on.

- [QLoRA: Efficient Finetuning of Quantized LLMs](https://arxiv.org/abs/2305.14314v1) (2023, [Q9](search-log.md#q9)). `dettmers2023`

  QLoRA trains low-rank adapters through a frozen four-bit model. The authors fine-tuned a 65B model on a single 48 GB GPU while retaining the performance of their 16-bit fine-tuning baseline. The memory saving concerns training, separate from quantizing a model for deployment.

- [Small Language Models Fine-Tuning to Enable Intent-Driven Management of Kubernetes Resources](https://doi.org/10.1109/access.2026.3732477) (2026, [C1](search-log.md#starting-papers-and-citations)). `brodimas2026`

  The authors compare six small model architectures and several fine-tuning methods for translating requests into Kubernetes commands, including live cluster execution. Fine-tuned Qwen3-0.6B completed 87% of tasks versus 94% for a commercial model. Executing an explicit request is narrower than diagnosing an unknown fault and restoring service.

- [AgentTuning: Enabling Generalized Agent Abilities for LLMs](https://aclanthology.org/2024.findings-acl.181/) (2024, [F2](search-log.md#f2)). `zeng2024`

  AgentTuning mixes selected interaction trajectories with general instruction data when tuning Llama 2. The authors report gains on unfamiliar agent tasks without loss of general ability. The mixed training data distinguish this approach from training only on reviewed repair trajectories.

- [FireAct: Toward Language Agent Fine-tuning](https://arxiv.org/abs/2310.05915v1) (2023, [F2](search-log.md#f2)). `chen2023`

  FireAct trains agents on trajectories from several tasks and prompting strategies. The authors find that varied examples can improve search-based question answering. This motivates examining the source and diversity of training traces, but answering a question does not require restoring a live system.

- [Small Models Struggle to Learn from Strong Reasoners](https://arxiv.org/abs/2502.12143v3) (2025, [D3](search-log.md#d3)). `li2025`

  For models with at most 3B parameters, longer reasoning traces and larger teachers did not consistently help. The authors test mixing simpler and more complex explanations. This cautions against ranking teachers by size alone; the reported student sizes and tasks differ from our repair experiments.

### Harness design and feedback

- ★ [SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering](https://arxiv.org/abs/2405.15793v3) (2024, [Q7](search-log.md#q7)). `yang2024`

  SWE-agent gives a model purpose-built commands for navigating repositories, editing files and running tests. It resolved 12.5% of SWE-bench tasks on the first attempt, and the authors show how interface choices shape agent behaviour. This motivates treating tools and observations as part of the experimental condition.

- [Beyond the Model: Demystifying Harness Effects in Software Engineering Agents](https://arxiv.org/abs/2609.32459v1) (2026, [Q7](search-log.md#q7)). `hu2026`

  The authors compare two coding harnesses across ten models and three benchmarks, then vary individual components. Structured tools and task-specific subagents helped most consistently on ProgramBench, while context compression could hurt. A more elaborate harness was not uniformly better across models or tasks.

- [The Interplay of Harness Design and Post-Training in LLM Agents](https://arxiv.org/abs/2606.25447v2) (2026, [Q7](search-log.md#q7)). `kim2026`

  The authors vary tool descriptions and observations during training in an extended ALFWorld environment. Agents trained with a carefully designed interface adapted better when tasks and tools changed; minimal interfaces led to large drops under stronger changes. Training gains can therefore depend on the interface used at evaluation.

- [Large Language Models Cannot Self-Correct Reasoning Yet](https://arxiv.org/abs/2310.01798v2) (2023, [seed](search-log.md#starting-papers-and-citations)). `huang2023`

  The authors ask models to revise reasoning without receiving external evidence. Corrections often failed and sometimes made answers worse. This distinguishes reconsidering a response from checking a proposed repair against live state.

### Reliability, uncertainty and cost

- [τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains](https://arxiv.org/abs/2406.12045v1) (2024, [Q10](search-log.md#q10)). `yao2024`

  τ-bench compares the database state after a tool-using conversation with the intended final state. Its `pass^k` measure asks whether all k trials succeed; in retail, `pass^8` was below 25% for the reported agents. This is stricter than averaging success over repeated runs.

- [Towards a Science of AI Agent Reliability](https://arxiv.org/abs/2602.16666v3) (2026, [Q10](search-log.md#q10)). `rabanser2026`

  The authors separate reliability into consistency, robustness, predictability and safety using twelve metrics. Across 15 models and two benchmarks, recent capability gains brought only small reliability improvements. Repeated repairs measure consistency, not every dimension of reliability.

- ★ [AI Agents That Matter](https://arxiv.org/abs/2407.01502v1) (2024, [Q18](search-log.md#q18)). `kapoor2024`

  The authors show how optimizing agent accuracy alone can reward expensive approaches and benchmark-specific shortcuts. They demonstrate that simpler designs can compete at lower cost and argue for held-out evaluation. This supports reporting resource use alongside repair success.

- ★ [Towards Reproducible LLM Evaluation: Quantifying Uncertainty in LLM Benchmark Scores](https://arxiv.org/abs/2410.03492v2) (2024, [seed](search-log.md#starting-papers-and-citations)). `blackwell2024`

  The authors repeat spatial reasoning tests to study how stochastic outputs affect mean scores and prediction intervals. They propose a way to estimate uncertainty when repetitions are costly. The study concerns repeated model answers rather than entire interactive repair trajectories.

- [Measuring confidence intervals for the machine translation evaluation metrics](https://aclanthology.org/2004.tmi-1.9/) (2004, [F1](search-log.md#f1)). `zhang2004`

  Zhang and Vogel use bootstrap intervals to compare translation systems and study how test-set size and the number of reference translations affect uncertainty. Their paired comparison is useful background for resampling shared scenarios rather than treating every attempt as an independent task.

- [The Hitchhiker's Guide to Testing Statistical Significance in Natural Language Processing](https://aclanthology.org/P18-1128/) (2018, [F1](search-log.md#f1)). `dror2018`

  The authors relate the choice of significance test to the task, evaluation measure and experimental design. Their selection protocol helps distinguish uncertainty in paired differences from a claim that one repair method is generally superior.

### Model architecture and inference

- [Attention Is All You Need](https://arxiv.org/abs/1706.03762v7) (2017, [seed](search-log.md#starting-papers-and-citations)). `vaswani2017`

  The Transformer replaces recurrence and convolution with attention for sequence modelling. It improved translation results while allowing more parallel training. This provides architectural background for the models, not a comparison of adaptation methods.

- [Understanding and Overcoming the Challenges of Efficient Transformer Quantization](https://arxiv.org/abs/2109.12948v1) (2021, [Q11](search-log.md#q11)). `bondarenko2021`

  The authors identify outliers in Transformer activations that encourage specific attention patterns and complicate quantization. Their BERT experiments on GLUE show that low-precision weights and embeddings can save memory with limited accuracy loss. The results do not directly measure generative agents.

- [LLM-QAT: Data-Free Quantization Aware Training for Large Language Models](https://arxiv.org/abs/2305.17888v1) (2023, [Q15](search-log.md#q15)). `liu2023qat`

  LLM-QAT uses model-generated data to train for lower precision without the original training corpus. On LLaMA models, it improved over training-free quantization, especially at low bit widths, and also covered the key-value cache. This differs from compressing weights only after training.

- [Better & Faster Large Language Models via Multi-token Prediction](https://arxiv.org/abs/2404.19737v1) (2024, [Q11](search-log.md#q11)). `gloeckle2024`

  The authors train several prediction heads to forecast upcoming tokens from a shared representation. Their 13B models solved more coding problems than next-token baselines, and four-token prediction yielded up to threefold inference speedups in their tests. These are separate training and runtime outcomes.

- [Fast Inference from Transformers via Speculative Decoding](https://arxiv.org/abs/2211.17192v2) (2022, [Q25](search-log.md#q25)). `leviathan2022`

  Speculative decoding lets a cheaper model propose tokens that the target model verifies in parallel while preserving the target distribution. The authors report a two- to threefold speedup on T5-XXL without retraining. This is a decoding technique, distinct from training a model to predict several tokens.

- [Gemma 4 Technical Report](https://arxiv.org/abs/2607.02770v2) (2026, [D4](search-log.md#d4)). `gemmateam2026`

  The technical report describes Gemma 4 architectures, reasoning modes and changes to inference efficiency. It provides model-family context for E2B and E4B. The precise checkpoints, quantization and runtime settings still come from the experiment records.

- [Gated Delta Networks: Improving Mamba2 with Delta Rule](https://arxiv.org/abs/2412.06464v3) (2024, [D5](search-log.md#d5)). `yang2024delta`

  Gated DeltaNet combines a gate that clears memory with a delta rule that updates selected information. The paper explains a mechanism behind the linear-attention layers in Qwen3.5, not the specifications or measured performance of the particular Qwen checkpoints.

## Conclusions

For the closest studies, check whether a repair was executed, whether recovery was independently verified, and which model, tools and budget stayed fixed across comparisons. For example, the original RAG paper explains the mechanism, the rank fusion paper explains retrieval, and the `kubectl` study tests a related operational use. None alone establishes the effect of the thesis RAG condition.

After selection, keep only the chosen, accessible papers in the local `papers/` directory, excluded from Git. For each paper read, record the version, supporting page or section, task, model, comparison, limitations and relevance before using it as a citation.

## Limitations

This is a targeted search, not a completed systematic literature review. The original web searches did not preserve every hit, so total screening and exclusion counts cannot be reconstructed. The two-index comparison covers only the first five results per query per index. Rankings can change, and preprints may have later peer-reviewed versions.

Citation tracing focused on KubeLLM. The search did not establish whether another study compares all six conditions under the same protocol. The closest skills comparisons cover other domains, and the fine-tuning studies use different objectives. Verify those differences before describing a research gap.

## Record verification

On 2026-12-28, two follow-up queries (Q26–Q27) added three papers on incident diagnosis and recovery. All 44 titles, years and identifiers were checked against arXiv, Crossref, Zenodo, PMLR or MLSys records. The summaries use the screened arXiv versions, the PMLR and Zenodo abstracts, the KubeLLM and [rank fusion](https://cormack.uwaterloo.ca/cormacksigir09-rrf.pdf) author copies, the [AIOpsLab paper](https://proceedings.mlsys.org/paper_files/paper/2025/file/d1f9e4a9f109b6e8b75ed362736f22ec-Paper-Conference.pdf) (§3.2), the RunbookFX abstract from Crossref and the OpenAlex abstracts for [Reflexion](https://openalex.org/W7222353773) and [Kubernetes command generation](https://openalex.org/W7212112301).

The 11 additions were checked against six versioned arXiv records, four ACL Anthology records and the authors' copy of the BM25 article. The downloader retrieved 52 of 55 PDFs across both rounds. IEEE and ACM declined automated requests for `suerkan2026`, `brodimas2026` and `xiao2026`. This is an access limitation, not a reason to exclude them.
