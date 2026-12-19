# Development summary

## Summary

The development stage compared every adaptation method with a reference that differs only by
that method, in three studies: the [development suite](../kaggle-development-suite/README.md)
(prompt, skill, RAG), the [Harness evaluation](../harness-development-evaluation/README.md) and
[fine-tuning](../fine-tuning/README.md). This study puts them side by side, with the best
available run of each, and adds what each method costs per attempt in tool calls, processed
tokens and time. It runs nothing new.

- **Prompt is the only method with a clear gain over the four models**: +0.094 [+0.039, +0.150]
  over baseline (+15%), clear on both Gemma models.
- **Skill and RAG add nothing over the prompt**: +0.016 [−0.038, +0.070] and +0.006
  [−0.042, +0.053]. With the three repeats for Gemma 4 E4B and Qwen3.5 9B, no model gains
  clearly from either; skill costs 63% more processed tokens.
- **Harness and fine-tuning help only the Gemma models, which stop before verifying the repair.**
  Harness: Gemma 4 E4B +0.158 (+23%) [+0.029, +0.292]; fine-tuning: Gemma 4 E2B +0.247 (+106%)
  [+0.010, +0.469]. Over the four models neither interval excludes zero.
- **Every gain costs work.** Fine-tuning makes the Gemma models run 3 to 4 times as many tool
  calls; on Qwen3.5 4B it cuts tool calls by 18% but takes 25% longer per attempt.

## Question

1. What does each method change in score, for each model and over the four models, on the best
   available evidence?
2. What does each method cost per attempt in tool calls, processed tokens and time?

## Method

- **Comparisons.** Prompt against baseline; skill and RAG against prompt; Harness against the
  same agent with its six mechanisms off (the ablation); fine-tuning (the Qwen3.5 9B teacher's
  adapters, D-063) against the base model, both under the prompt agent.
- **Runs.** No new runs; the evidence is the raw attempts of the three studies.

  | Comparison         | Scenarios      | Runs                                                     | Attempts per arm |
  | ------------------ | -------------- | -------------------------------------------------------- | ---------------: |
  | Prompt, skill, RAG | 46 development | Gemma 4 E2B, Qwen3.5 4B: the single run                  |               46 |
  |                    |                | Gemma 4 E4B, Qwen3.5 9B: the three repeats               |              138 |
  | Harness            | 46 development | one run                                                  |               46 |
  | Fine-tuning        | 8 validation   | two runs of 3 attempts per scenario, 65,536-token window |               48 |

  For Gemma 4 E4B and Qwen3.5 9B the repeats replace the single run, which the development
  suite showed to be unreliable near the ceiling. The repeats ran with the 8,192-token response
  cap, which no attempt reached.

- **Score.** Macro score (mean over scenarios of the scenario's mean score, 0 to 1). Differences
  are paired per scenario with a 95% bootstrap interval over scenarios (D-049), all from the
  benchmark's `analyze --by-model`. The mean over models averages the four models' differences
  in each scenario and resamples scenarios. A fine-tuned model's attempts are counted as its base
  model's (`--base-model`), so that the adapter is paired with its base.
- **Cost.** Mean per attempt of tool calls, processed tokens (prompt plus completion tokens,
  summed over the attempt's responses) and wall-clock seconds. Seconds compare only within one
  comparison, because the studies ran on different hardware and concurrency.

## Results

Each section below describes the method, shows one figure per comparison and states what the
values show. In every figure: **Score** is the macro score of the reference (grey) and the method;
**Score difference** is the method minus the reference, paired per scenario, with its 95%
interval, and a filled point (bold value) marks an interval that excludes zero; **Tool calls** and
**Tokens** are means per attempt, reference → method, tokens being processed tokens; **time** is
the mean over the four models of the relative change in seconds per attempt.

### Prompt

Baseline gets only the task. The prompt adds a system instruction on how to work: find the
problem, repair its cause and verify the effect.

![Prompt against baseline](img/prompt.png)

_Prompt against baseline, 46 development scenarios._

The prompt raises the score by 0.09 on average (+15%) [+0.04, +0.15], clearly on both Gemma
models: by 45% on Gemma 4 E2B and by 29% on Gemma 4 E4B. It costs 4 more tool calls per attempt
on average (+26%).

### Skill

Skill extends the prompt with descriptions of Kubernetes subsystems (RBAC, networking, volumes
and others) and reference material the model loads when it needs it.

![Skill against prompt](img/skill.png)

_Skill against prompt, 46 development scenarios._

The mean difference, +0.02 (+2%) [−0.04, +0.07], is within noise, and no model gains clearly.
Skill raises processed tokens by 50–100% and adds 2–6 tool calls per attempt (+10–26%).

### RAG (retrieval-augmented generation)

RAG extends the prompt with a `search_docs` tool that the model calls when it decides to; nothing
is added to the context up front. The tool searches the official Kubernetes 1.37 documentation
(the version the clusters run), split into windows of about 1.5 KiB. Search is hybrid: keyword
matching (BM25) combined with semantic search on EmbeddingGemma 300M embeddings, and the model
gets the five best windows ([retrieval design](../retrieval-design/README.md)).

![RAG against prompt](img/rag.png)

_RAG against prompt, 46 development scenarios._

On average +0.01 (+1%) [−0.04, +0.05], with no clear difference on any model; tool calls rise by
3% and time per attempt hardly changes. The Qwen models use the search, Gemma 4 E4B rarely
searches, and Gemma 4 E2B does not use what it finds
([development suite](../kaggle-development-suite/README.md)).

### Harness

The Harness combines skill and RAG with six runtime mechanisms. The main one is the check before
finishing: when the model tries to finish, it gets the cluster's current problems. The others are
a patch syntax check, a server-side dry run, the `rollout_wait` and `inspect` tools and a loop
notice. The reference is the same agent with the mechanisms off.

![Harness against the same agent with the mechanisms off](img/harness.png)

_Harness against the same agent with its mechanisms off, 46 development scenarios._

The only clear gain is on Gemma 4 E4B (+0.16, +23%): the model knows the repair but finishes
before verifying it, and the check halves its early stops, from 18 to 9 of 46. Gemma 4 E2B
usually finishes again after the check, because it does not know the repair, and the Qwen models
run into the turn limit more often than they reach the check
([Harness evaluation](../harness-development-evaluation/README.md)). On average +0.04 (+6%)
[−0.01, +0.10], at 2–5 more tool calls (+6–22%) and 14–89% more time.

### Fine-tuning

LoRA adapters were trained on Qwen3.5 9B trajectories from the 38 training scenarios (D-063). The
reference is the base model under the same prompt; both run on the 8 validation scenarios.

![Fine-tuning against the base model](img/fine-tuning.png)

_Fine-tuned model against the base model, 8 validation scenarios._

The gain shrinks as the base gets stronger: Gemma 4 E2B +0.25 (+106%, more than double, a clear
gain), Gemma 4 E4B +0.11 (+17%), the Qwen models about +0.01 (+2%); over the
four models +0.10 (+16%) [−0.03, +0.21]. The adapter adds no knowledge but changes when the
model stops: Gemma 4 E2B stops early in 4 instead of 39 of 48 attempts and makes 3 to 4 times as
many tool calls ([fine-tuning](../fine-tuning/README.md)). On Qwen3.5 4B fine-tuning leaves the
score unchanged but orders the work: 18% fewer tool calls and fewer turn-limit endings (18
instead of 26 of 48). Each attempt still takes 25% longer, because the model writes longer
responses per turn (241 instead of 180 generated tokens).

### Summary

| Method      | Score change                    | When and how it helps                                                                                                                                             | Cost                                                |
| ----------- | ------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------- |
| Prompt      | **+0.09** (+15%) [+0.04, +0.15] | Always, as the base; most for the weaker Gemma models, whose way of working it orders.                                                                            | +4.2 calls (+26%), +36K tokens (+30%), time +64%    |
| Skill       | +0.02 (+2%) [−0.04, +0.07]      | Does not raise the score over the prompt. The model gets knowledge whose absence did not cause the failures.                                                      | +3.5 calls (+17%), +100K tokens (+63%), time +20%   |
| RAG         | +0.01 (+1%) [−0.04, +0.05]      | Does not raise the score over the prompt. The Qwen models search; the Gemma models barely use the results.                                                        | +0.5 calls (+3%), +39K tokens (+25%), time −2%      |
| Harness     | +0.04 (+6%) [−0.01, +0.10]      | When the model knows the repair but finishes before verifying it: the check shows it the unsolved problems (Gemma 4 E4B: +0.16, +23%).                            | +3.1 calls (+13%), +51K tokens (+19%), time +42%    |
| Fine-tuning | +0.10 (+16%) [−0.03, +0.21]     | When the model stops too early: the adapter teaches persistence, not knowledge (Gemma 4 E2B: +0.25, +106%). It does not help models that already work to the end. | +10.9 calls (+46%), +159K tokens (+71%), time +120% |

Means over the four models; tool calls and processed tokens per attempt and time against each
method's own reference. Bold: the mean difference's interval excludes zero. Clear gains on single
models (the Harness on Gemma 4 E4B, fine-tuning on Gemma 4 E2B) show in the figures above.

![Score difference against extra tool calls per attempt](img/cost.png)

_Score difference against extra tool calls per attempt; one point is one model under one
method, a filled point a difference whose interval excludes zero._

## Conclusions

- **The Qwen models work long, the Gemma models finish too soon.** After the repair the Qwen
  models keep checking that everything works, often up to the 50-turn limit: of the 89 Qwen
  attempts under prompt, skill and RAG that ended at the turn limit, 51 had already fully
  repaired the cluster. The Gemma models finish after a dozen turns, before verifying the repair,
  and that is the main cause of their failures. The Qwen models, which already work persistently,
  gain clearly from no method.
- **Prompt, Harness and fine-tuning help the models that organise their work badly**, each in its
  own way. The prompt asks outright for the repair to be verified. The Harness adds a safeguard in
  the environment: when the model wants to finish, it shows the cluster's unsolved problems. This
  helps Gemma 4 E4B (+23%), which knows the repair but does not complete it; Gemma 4 E2B does not
  benefit, because it does not know how to finish the repair. Fine-tuning teaches the model the
  way a stronger model (Qwen3.5 9B) works, persistent checking included, and Gemma 4 E2B gains
  the most from it (more than double the score).
- **Skill and RAG pass on knowledge the model cannot put to use.** The model gets subsystem
  descriptions or documentation windows but does not always turn them into action: Gemma 4 E4B
  rarely searches, and Gemma 4 E2B finds the right pages but does not use them. Missing knowledge
  was not the main problem; the way of working was.
- **Every gain costs longer work, and the methods do not add up.** Fine-tuning makes the Gemma
  models work 3 to 4 times longer, the Harness some tens of percent longer. The fine-tuned
  Gemma 4 E2B did worse inside the Harness (−0.22 on the validation scenarios,
  [Harness evaluation](../harness-development-evaluation/README.md)), because both methods correct
  the same behaviour.
- **The final experiment repeats this comparison with more power:** the same models and
  conditions on 24 held-out scenarios, five attempts each, to resolve differences that one
  attempt left within noise (D-044, D-045).

## Limitations

- The comparisons ran on different hardware, context windows (32,768 tokens for prompt, skill and
  RAG; 65,536 for Harness and fine-tuning) and scenario sets (fine-tuning on the 8 validation
  scenarios), so absolute scores and seconds compare only within one comparison.
- Gemma 4 E2B and Qwen3.5 4B have one attempt per scenario under prompt, skill and RAG; their
  intervals are wide.
- The mixed prompt, skill and RAG evidence combines runs of two benchmark revisions (`0adf206`
  for the single runs, `c17a957` with the response cap for the repeats), and the Qwen3.5 9B
  repeats ran at 12 concurrent agents.

## Evidence

[`results.py`](results.py) (`uv run results.py` from the repository root) runs the
benchmark's `analyze` on each comparison, prints the tables behind the figures and draws them
into [img/](img/). The runs it reads:

- Prompt, skill and RAG: Gemma 4 E2B
  [`run-2026-10-10-00-59-11-464Z`](../kaggle-development-suite/raw/gemma-4-e2b/) and Qwen3.5 4B
  [`run-2026-10-10-07-29-56-565Z`](../kaggle-development-suite/raw/qwen35-4b/) (single runs);
  Gemma 4 E4B [`run-2026-10-10-21-20-09-596Z`](../kaggle-development-suite/raw/repeats/gemma-4-e4b/)
  and Qwen3.5 9B [`run-2026-10-11-06-23-49-773Z`](../kaggle-development-suite/raw/repeats/qwen35-9b/)
  (three repeats each).
- Harness and ablation: `RUNS` in the [Harness study's results.py](../harness-development-evaluation/results.py).
- Fine-tuning: `CONTEXT_RUNS` and `CONTEXT_SECOND_RUNS` in the
  [fine-tuning study's results.py](../fine-tuning/results.py).
