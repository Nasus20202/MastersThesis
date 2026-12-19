"""Tables of the Harness development evaluation (#35): Harness and ablation
on the 46 development scenarios, and the development suite's skill and RAG
runs as the reference.

Run from the repository root:
    python3 docs/research/harness-development-evaluation/results.py
"""

import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from analyze import compare, describe  # noqa: E402

HERE = Path(__file__).parent
RAW = HERE / "raw" / "benchmark"
SUITE = HERE.parent / "kaggle-development-suite" / "raw"
MECHANISMS = [
    "check_before_finishing",
    "patch_syntax_check",
    "server_dry_run",
    "rollout_wait",
    "inspect",
    "loop_notice",
]
NEAR_LIMIT = 49_152  # 75% of the 65,536-token window: D-069 revisit

# model -> (Harness run, ablation run, development suite run); None: not run yet
RUNS = {
    "Gemma 4 E2B": ("run-2026-12-05-22-44-27-429Z", "run-2026-12-05-23-12-48-284Z", "gemma-4-e2b/run-2026-10-10-00-59-11-464Z"),
    "Gemma 4 E4B": ("run-2026-12-05-22-48-06-971Z", "run-2026-12-05-23-32-58-333Z", "gemma-4-e4b/run-2026-10-10-12-42-20-677Z"),
    "Qwen3.5 4B": (
        "run-2026-12-05-22-35-07-294Z",
        "run-2026-12-06-00-02-39-626Z",
        "qwen35-4b/run-2026-10-10-07-29-56-565Z",
    ),
    "Qwen3.5 9B": ("run-2026-12-05-23-33-36-665Z", "run-2026-12-06-00-44-02-022Z", "qwen35-9b/run-2026-10-10-12-24-44-626Z"),
}

# Fine-tuned adapters (D-063) in the Harness on the 8 validation scenarios,
# 3 attempts each (researcher, 2026-12-06); None: not run yet.
FINE_TUNED_HARNESS = {"Gemma 4 E2B": "run-2026-12-06-00-16-01-374Z", "Gemma 4 E4B": "run-2026-12-06-00-15-05-563Z"}


def fine_tuning_study():
    spec = importlib.util.spec_from_file_location("fine_tuning", HERE.parent / "fine-tuning" / "results.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def condition_runs():
    """model -> condition -> runs."""
    return {
        model: {
            "Harness": [(RAW / harness, "harness")],
            "ablation": [(RAW / ablation, "harness")],
            "skill": [(SUITE / suite, "skill")],
            "RAG": [(SUITE / suite, "rag")],
        }
        for model, (harness, ablation, suite) in RUNS.items()
    }


def criterion_rate(summary, readiness):
    """Share of passed criteria among readiness criteria (id names
    readiness) or among the others."""
    results = [c["passed"] for a in summary["rows"] for c in a["criteria"] if ("ready" in c["id"]) == readiness]
    return sum(results) / len(results) if results else float("nan")


def outcome_row(model, name, s):
    u = s["usage"]
    near = sum(a["peak_context_tokens"] >= NEAR_LIMIT for a in s["rows"])
    return (
        f"| {model} | {name} | {s['attempts']} | {s['macro']:.3f} | {s['full_success']} | {u['unconfirmed_attempts']}"
        f" | {u['turn_limit_attempts']} | {u['timeout_attempts']} | {u['turns']:.1f}"
        f" | {u['prompt_tokens'] + u['completion_tokens']:,.0f} | {u['max_peak_context_tokens']:,}"
        f" | {near} | {u['failed_changes'] / u['attempts']:.2f} | {u['seconds']:.0f} |"
    )


def main():
    runs = condition_runs()
    conditions = ["Harness", "ablation", "skill", "RAG"]
    data = {name: describe({model: r[name] for model, r in runs.items()}) for name in conditions}

    print("## Outcomes\n")
    print("| Model | Condition | Attempts | Macro | Full | Early stops | Turn limit | Timeouts | Turns | Tokens | Peak context | ≥48K | Failed changes | Seconds |")
    print("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for model in RUNS:
        for name in conditions:
            print(outcome_row(model, name, data[name][model]))

    print("\n## Paired differences per scenario, 95% bootstrap interval\n")
    for new, old in [("Harness", "ablation"), ("Harness", "skill"), ("Harness", "RAG"), ("ablation", "skill"), ("ablation", "RAG")]:
        per_model, pooled, _ = compare({model: (r[new], r[old]) for model, r in runs.items()})
        print(f"### {new} − {old}\n")
        for model in RUNS:
            point, lo, hi = per_model[model]
            print(f"- {model}: {point:+.3f} [{lo:+.3f}, {hi:+.3f}]")
        print(f"- mean over {len(per_model)} models: {pooled[0]:+.3f} [{pooled[1]:+.3f}, {pooled[2]:+.3f}]\n")

    print("## Mechanism firings per attempt\n")
    print("| Model | Condition | " + " | ".join(MECHANISMS) + " |")
    print("| --- | --- |" + " ---: |" * len(MECHANISMS))
    for model in RUNS:
        for name in ["Harness", "ablation"]:
            u = data[name][model]["usage"]
            fired = u.get("mechanisms") or {}
            print(f"| {model} | {name} | " + " | ".join(f"{fired.get(m, {}).get('firings', 0) / u['attempts']:.2f}" for m in MECHANISMS) + " |")

    print("\n## How Harness attempts end after the check before finishing fired\n")
    print("| Model | Attempts with the check | Full repair | Stopped again | Turn limit | Timeout |")
    print("| --- | ---: | ---: | ---: | ---: | ---: |")
    for model in RUNS:
        fired = [a for a in data["Harness"][model]["rows"] if (a.get("mechanisms") or {}).get("check_before_finishing")]
        ends = [a.get("termination") for a in fired]
        stopped = sum(a.get("termination") == "completed" and not a["full_success"] for a in fired)
        print(f"| {model} | {len(fired)} | {sum(a['full_success'] for a in fired)} | {stopped} | {ends.count('turn_limit')} | {ends.count('timeout')} |")

    print("\n## Criteria passed, readiness and other (question 4)\n")
    print("| Model | Condition | Readiness criteria | Other criteria |")
    print("| --- | --- | ---: | ---: |")
    for model in RUNS:
        for name in ["Harness", "ablation"]:
            s = data[name][model]
            print(f"| {model} | {name} | {criterion_rate(s, True):.3f} | {criterion_rate(s, False):.3f} |")

    print("\n## Fine-tuned adapters in the Harness, 8 validation scenarios\n")
    fine_tuning = fine_tuning_study()
    validation = fine_tuning.VALIDATION
    whole = fine_tuning.context_runs()
    arms = {
        ("base", "prompt"): {m: [(fine_tuning.RAW / r, "prompt") for r in whole[m]["base"]] for m in FINE_TUNED_HARNESS},
        ("fine-tuned", "prompt"): {m: [(fine_tuning.RAW / r, "prompt") for r in whole[m]["qwen"]] for m in FINE_TUNED_HARNESS},
        ("base", "Harness"): {m: runs[m]["Harness"] for m in FINE_TUNED_HARNESS},
        ("fine-tuned", "Harness"): {m: [(RAW / run, "harness")] for m, run in FINE_TUNED_HARNESS.items()},
    }
    described = {arm: describe(groups, validation) for arm, groups in arms.items()}
    print("| Model | Model weights | Agent | Attempts | Macro | Full | Early stops | Turn limit |")
    print("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for model in FINE_TUNED_HARNESS:
        for (weights, agent), by_model in described.items():
            s = by_model[model]
            u = s["usage"]
            print(f"| {model} | {weights} | {agent} | {s['attempts']} | {s['macro']:.3f} | {s['full_success']} | {u['unconfirmed_attempts']} | {u['turn_limit_attempts']} |")
        for other in [("fine-tuned", "prompt"), ("base", "Harness")]:
            per_model, _, _ = compare({model: (arms[("fine-tuned", "Harness")][model], arms[other][model])}, validation)
            point, lo, hi = per_model[model]
            print(f"\n- {model}, fine-tuned + Harness − {' + '.join(other)}: {point:+.3f} [{lo:+.3f}, {hi:+.3f}]")
        print()


if __name__ == "__main__":
    main()
