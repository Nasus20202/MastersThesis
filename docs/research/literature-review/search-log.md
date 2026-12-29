# Search log

## Review searches

On 28 December 2026, two searches covered operational incidents (A) and adaptation methods (B). A supplementary title search (T) checked for Kubernetes papers missed by relevance ranking. The [request log](search-results/requests.csv) records exact expressions, URLs, UTC times, reported totals and response status. The [screening register](search-results/screening.csv) lists the documents in each result set, including duplicates. For example, `CA07` is the seventh Crossref result for A.

| Source                                                    |   A |   B |   T | Search field                                                       |
| --------------------------------------------------------- | --: | --: | --: | ------------------------------------------------------------------ |
| OpenAlex (O)                                              |  20 |  20 |  11 | Search across titles, abstracts and indexed text; T in titles only |
| Crossref (C)                                              |  10 |  10 |     | Bibliographic keywords                                             |
| arXiv (X)                                                 |  10 |  10 |     | Abstract                                                           |
| [PG library catalogue](https://katalogbpg.pg.edu.pl/) (P) |   2 |   2 |     | Public catalogue, all resources, relevance order                   |
| Recorded positions                                        |  42 |  42 |  11 |                                                                    |

The counts refer to the records retrieved, not all hits. OpenAlex returned 2,689 and 179,643 matches for A and B; Crossref reported 410,385 and 128,707. The review uses their first ranked pages, not random samples. Search T returned all 11 hits within a limit of 40. Both catalogue searches and arXiv A also fit on one page. The date range was 1 January 2022 through 28 December 2026 (arXiv submission date; publication date for the two indexes; year checked after retrieval for PG).

### A. Incident diagnosis and repair

```text
("large language model" OR "large language models" OR "LLM" OR "SLM" OR "small language model")
AND ("LLM agents" OR "autonomous agents" OR "AI agents" OR "agentic AI" OR "tool use" OR "tool calling")
AND ("Kubernetes" OR "K8s" OR "container orchestration" OR "cloud-native" OR "AIOps" OR "site reliability engineering")
AND ("troubleshooting" OR "incident diagnosis" OR "fault localization" OR "root cause analysis" OR "remediation" OR "incident resolution" OR "automated repair")
```

Crossref and PG: `Kubernetes LLM agents incident diagnosis remediation`.

### B. Adaptation methods

```text
("language model" OR "LLM" OR "SLM")
AND ("agent" OR "tool use" OR "function calling")
AND ("prompt engineering" OR "agent skills" OR "retrieval augmented generation" OR "RAG" OR "fine-tuning" OR "LoRA" OR "agent harness")
AND ("evaluation" OR "comparison" OR "benchmark")
```

Crossref and PG: `language model agents adaptation prompting skills retrieval fine-tuning evaluation`.

OpenAlex received the Boolean strings above. arXiv used the same terms with `abs:` on each phrase and a submission-date filter. No record in the first pages of B met the direct incident criteria. The supporting comparisons come from A and the preliminary collection.

### T. Title check

```text
Kubernetes AND (troubleshooting OR remediation OR repair)
AND (LLM OR agent OR "language model" OR "language models" OR agents OR LLMs)
```

This additional search followed inspection of A and B. It recovered two records already seen, including OperAID, and nine other records. ARBITER reports a live action but not a complete repair rate. Search T misses papers that use a benchmark name in place of “Kubernetes”.

### Coverage gaps

Neither query produced a usable page at IEEE Xplore (HTTP 418), ACM Digital Library (403) or Springer Nature Link (503). Blank counts in the request log mean unavailable, not zero. Publications from those venues found through other indexes retain their actual discovery route. In addition, although the [review eligibility criteria](README.md#method) admitted both English and Polish reports, all search strings in A, B and T (including those run in the PG library catalogue) used English keywords only; Polish-only works without English titles, abstracts or subject headings may therefore have been missed. For an institutional update, rerun A and B through the library (adding Polish synonyms where appropriate), export the first page in BibTeX or RIS and reconcile it with the register before changing the synthesis.

## Preliminary discovery

The searches below explain the origin of the [preliminary collection](candidates.md). Only its 55 bibliography records entered the review as a supplementary set. The pilot and comparison rows are historical evidence, not additional screened records.

On 28 December 2026, the search identified [55 candidates](candidates.md#candidate-publications): six starting papers, 34 from web searches, four citing KubeLLM, six from follow-up searches and five from direct lookups. Each paper counts once, even when several searches returned it.

The index searches checked whether the same papers appeared among the highest-ranked results. The pilot used identical keywords and the first five results per index (originally S1–S6, now P1–P6 in the CSV files). The expanded search used the first 20 results per index. Both runs used the default ranking without year or language filters.

### Earlier comparison queries

OpenAlex searched titles, abstracts and available full text with Boolean expressions. Crossref ranked bibliographic matches to the corresponding keywords. The CSV files include the exact request URLs and retrieval times in UTC.

| ID  | Topic                       | OpenAlex                                                                                                                                   | Crossref                                                                            |
| --- | --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------- |
| S1  | Kubernetes troubleshooting  | `Kubernetes AND ("LLM agent" OR "language model") AND (troubleshooting OR remediation) AND (benchmark OR evaluation)`                      | `Kubernetes troubleshooting remediation benchmarks for LLM agents`                  |
| S2  | Adaptation methods          | `("LLM agents" OR "language agents") AND (prompting OR skills OR harness) AND (retrieval OR "fine-tuning") AND (comparison OR evaluation)` | `LLM agents comparing prompting skills retrieval fine-tuning harnesses`             |
| S3  | Small models and tool calls | `"small language models" AND ("tool calling" OR "function calling") AND (local OR deployment OR edge)`                                     | `small language models tool calling on-device deployment`                           |
| S4  | Agent training              | `("language agents" OR "LLM agents") AND trajectories AND ("fine-tuning" OR distillation OR "imitation learning")`                         | `language agent fine-tuning interaction trajectories distillation`                  |
| S5  | Reliability and cost        | `("LLM agents" OR "AI agents") AND (reliability OR "partial success") AND (repeated OR uncertainty OR bootstrap OR cost)`                  | `LLM agent reliability repeated evaluation partial success uncertainty cost`        |
| S6  | Inference efficiency        | `"language models" AND (quantization OR "quantization-aware training") AND ("speculative decoding" OR "multi-token prediction")`           | `language model inference quantization speculative decoding multi-token prediction` |

### Earlier comparison results

| Query      | OpenAlex | Crossref | Distinct IDs | Existing candidates                          |
| ---------- | -------: | -------: | -----------: | -------------------------------------------- |
| S1         |       20 |       20 |           37 | `dejesus2025`, `ouyang2026`, `suerkan2026`   |
| S2         |       20 |       20 |           39 | `chen2023`                                   |
| S3         |       20 |       20 |           38 | `erdogan2024`, `haque2025`, `kavathekar2025` |
| S4         |       20 |       20 |           40 | `chen2023`                                   |
| S5         |       20 |       20 |           40 | `kapoor2024`, `rabanser2026`                 |
| S6         |       20 |       20 |           38 | `leviathan2022`                              |
| All topics |      120 |      120 |          225 | 10 distinct candidates                       |

Ten of the 55 candidates appeared in the expanded results. FireAct (`chen2023`) appeared under both adaptation and training. The totals count it once.

The 240 results contained 225 distinct identifiers after counting each DOI once and using the OpenAlex ID where no DOI was available. A preprint and its published version can have different identifiers. To match candidates, we compared DOIs, arXiv IDs without version suffixes and titles ignoring case, spacing and punctuation.

The expanded search returned [OperAID](https://doi.org/10.1109/netsoft70012.2026.11603505) in both indexes. Its [abstract](https://openalex.org/W7169132615) describes fault injection and execution-based verification on a live Kubernetes deployment. It compares tool access rather than the six adaptation conditions and remains outside the 55 candidates.

### Result files

| File                                        | Contents                                                             |
| ------------------------------------------- | -------------------------------------------------------------------- |
| [OpenAlex](search-results/openalex.csv)     | 120 expanded results, 30 pilot results and 17 records citing KubeLLM |
| [Crossref](search-results/crossref.csv)     | 120 expanded results and 30 pilot results                            |
| [Web search](search-results/web-search.csv) | Starting papers, original queries, follow-ups and direct lookups     |

Ranks are local to a query and index. Filter by `query_id` to see the returned documents in order. An empty `citation_key` means no link to the candidate bibliography. Unscreened records are not exclusions. The pilot returned 59 identifiers in 60 positions and is excluded from the expanded counts.

### Web searches

The [web search file](search-results/web-search.csv) pairs each query with the documents it returned. Q1–Q25 used ChatGPT web search. The original notes list only retained papers, so ranks are blank. “No additional candidate” does not mean zero hits. Q26–Q27 and F1–F4 used Devin web search; the recorded order includes alternate versions and project pages.

### Direct lookups

The [project sources](../../sources.md) and retrieval implementation led to D1–D5: BM25, EmbeddingGemma, teacher choice, Gemma 4 and Gated DeltaNet. These are source lookups, not keyword searches.

For D1, the [authors' PDF](https://www.staff.city.ac.uk/~sbrp622/papers/foundations_bm25_review.pdf) gives volume 3, issue 4, pages 333–389. The [Crossref record](https://api.crossref.org/works/10.1561/1500000019) gives volume 4, issues 1–2, pages 1–174 for the same DOI. The bibliography follows the PDF.

## Citation tracing

The starting papers were [KubeLLM](https://doi.org/10.1109/cloud-summit64795.2025.00024), [AgentBench](https://arxiv.org/abs/2308.03688v3), [LoRA](https://arxiv.org/abs/2106.09685v2), [Self-correction without feedback](https://arxiv.org/abs/2310.01798v2), [Evaluation uncertainty](https://arxiv.org/abs/2410.03492v2), [Attention Is All You Need](https://arxiv.org/abs/1706.03762v7). The [author’s publication list](https://www.cs.utsa.edu/~plama/pub.htm) identifies the [KubeLLM paper](https://www.cs.utsa.edu/~plama/papers/KubeLLM_CameraReady.pdf). Its reference 10 is the original RAG paper, already counted under Q8.

**C1.** An OpenAlex [title search](https://api.openalex.org/works?filter=title.search:LLM-Based%20Multi-Agent%20Framework%20For%20Troubleshooting%20Distributed%20Systems) identified KubeLLM as `W4413157003`. The [forward search](https://api.openalex.org/works?filter=cites:W4413157003) used `filter=cites:W4413157003`. Four of 17 records were retained for Kubernetes operations or executable runbooks. The Reflexion thesis was set aside because it may overlap with the journal article. The guardrails entry uses the specific Zenodo version rather than the concept DOI.

The four retained records were `xiao2026`, `brodimas2026`, `suerkan2026` and `barros2026`. Their positions in the original response appear under C1 in the OpenAlex file.

### Record checks

Most summaries use the linked abstracts or versioned preprints. Additional sources were the authors' copies of KubeLLM and [rank fusion](https://cormack.uwaterloo.ca/cormacksigir09-rrf.pdf), [AIOpsLab §3.2](https://proceedings.mlsys.org/paper_files/paper/2025/file/d1f9e4a9f109b6e8b75ed362736f22ec-Paper-Conference.pdf), the [RunbookFX abstract](https://api.crossref.org/works/10.1145/3828675) and OpenAlex abstracts for [Reflexion](https://openalex.org/W7222353773) and [Kubernetes command generation](https://openalex.org/W7212112301). The [Zenodo record](https://zenodo.org/records/25140310) identifies the screened version of the guardrails study.
