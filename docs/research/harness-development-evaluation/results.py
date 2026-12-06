"""Tables of the Harness development evaluation (#35): Harness and ablation
on the 46 development scenarios, and the development suite's skill and RAG
runs as the reference.

Run from the repository root:
    python3 docs/research/harness-development-evaluation/results.py
"""

import importlib.util
import json
import random
import re
import statistics
from pathlib import Path

HERE = Path(__file__).parent
RAW = HERE / "raw" / "benchmark"
SUITE = HERE.parent / "kaggle-development-suite" / "raw"
SEED, RESAMPLES = 0, 10_000
MECHANISMS = [
    "check_before_finishing",
    "patch_syntax_check",
    "server_dry_run",
    "rollout_wait",
    "inspect",
    "loop_notice",
]
# A bash call running a writing kubectl command (shared-settings study).
WRITE = re.compile(r"\bkubectl\b.*\b(apply|patch|edit|set|delete|scale|create|replace|label|annotate|rollout\s+(undo|restart)|expose|taint|cordon|uncordon|drain)\b")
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


def pool_runs(raw, runs, condition):
    out = {}
    for run in runs:
        for scenario, rows in attempts(raw / run, condition).items():
            out.setdefault(scenario, []).extend(rows)
    return out


def attempts(run_dir, condition):
    """scenario -> list of attempt records of one condition in one run."""
    out = {}
    for path in sorted(run_dir.glob(f"*/{condition}/0*.json")):
        attempt = json.loads(path.read_text())
        agent = attempt.get("agent", {})
        usage = agent.get("token_usage", {})
        out.setdefault(path.parts[-3], []).append(
            {
                "score": attempt["grading"]["score"],
                "full": attempt["grading"]["full_success"],
                "criteria": attempt["grading"].get("criteria", []),
                "termination": agent.get("termination", "setup_failure"),
                "turns": agent.get("turns", 0),
                "tokens": usage.get("total_tokens", 0),
                "peak": usage.get("peak_context_tokens", 0),
                "seconds": agent.get("duration_seconds", 0),
                "firings": agent.get("harness", {}).get("counts", {}),
                "failed_writes": sum(
                    1
                    for call in agent.get("tool_calls", [])
                    if call["call"]["name"] == "bash"
                    and WRITE.search(call.get("details", {}).get("command", ""))
                    and call.get("details", {}).get("exit_code", 0) != 0
                ),
            }
        )
    return out


def macro(data):
    return statistics.mean(statistics.mean(a["score"] for a in rows) for rows in data.values())


def summary(data):
    rows = [a for s in data for a in data[s]]
    return {
        "attempts": len(rows),
        "macro": macro(data),
        "full": sum(a["full"] for a in rows),
        "stopped": sum(a["termination"] == "completed" and not a["full"] for a in rows),
        "limit": sum(a["termination"] == "turn_limit" for a in rows),
        "timeout": sum(a["termination"] == "timeout" for a in rows),
        "turns": statistics.mean(a["turns"] for a in rows),
        "tokens": statistics.mean(a["tokens"] for a in rows),
        "peak": max(a["peak"] for a in rows),
        "near_limit": sum(a["peak"] >= NEAR_LIMIT for a in rows),
        "failed_writes": statistics.mean(a["failed_writes"] for a in rows),
        "seconds": statistics.mean(a["seconds"] for a in rows),
    }


def differences(new, old):
    """Per scenario, new's mean score minus old's."""
    return [
        statistics.mean(a["score"] for a in new[s]) - statistics.mean(a["score"] for a in old[s])
        for s in new
        if s in old
    ]


def bootstrap(pairs, rng):
    """{model: diffs} -> {model: (point, lo, hi)} and the mean over models,
    resampling scenarios within each model (D-049)."""
    draws = {model: [] for model in pairs}
    pooled = []
    for _ in range(RESAMPLES):
        means = []
        for model, diffs in pairs.items():
            means.append(statistics.mean(rng.choice(diffs) for _ in diffs))
            draws[model].append(means[-1])
        pooled.append(statistics.mean(means))

    def interval(values, point):
        values = sorted(values)
        return point, values[int(0.025 * RESAMPLES)], values[int(0.975 * RESAMPLES) - 1]

    points = {model: statistics.mean(diffs) for model, diffs in pairs.items()}
    return (
        {model: interval(draws[model], points[model]) for model in pairs},
        interval(pooled, statistics.mean(points.values())),
    )


def criterion_rates(data, readiness):
    """Share of passed criteria among readiness criteria (id names
    readiness) or among the others."""
    results = [
        c["passed"]
        for rows in data.values()
        for a in rows
        for c in a["criteria"]
        if ("ready" in c["id"]) == readiness
    ]
    return sum(results) / len(results) if results else float("nan")


def main():
    rng = random.Random(SEED)
    data = {}
    for model, (harness, ablation, suite) in RUNS.items():
        data[model] = {
            "Harness": attempts(RAW / harness, "harness") if harness else None,
            "ablation": attempts(RAW / ablation, "harness") if ablation else None,
            "skill": attempts(SUITE / suite, "skill"),
            "RAG": attempts(SUITE / suite, "rag"),
        }

    print("## Outcomes\n")
    print("| Model | Condition | Attempts | Macro | Full | Early stops | Turn limit | Timeouts | Turns | Tokens | Peak context | ≥48K | Failed writes | Seconds |")
    print("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for model, conditions in data.items():
        for name, d in conditions.items():
            if d is None:
                continue
            s = summary(d)
            print(
                f"| {model} | {name} | {s['attempts']} | {s['macro']:.3f} | {s['full']} | {s['stopped']}"
                f" | {s['limit']} | {s['timeout']} | {s['turns']:.1f} | {s['tokens']:,.0f} | {s['peak']:,}"
                f" | {s['near_limit']} | {s['failed_writes']:.2f} | {s['seconds']:.0f} |"
            )

    print("\n## Paired differences per scenario, 95% bootstrap interval\n")
    for new, old in [("Harness", "ablation"), ("Harness", "skill"), ("Harness", "RAG"), ("ablation", "skill"), ("ablation", "RAG")]:
        pairs = {
            model: differences(c[new], c[old])
            for model, c in data.items()
            if c[new] is not None and c[old] is not None
        }
        if not pairs:
            continue
        per_model, pooled = bootstrap(pairs, rng)
        print(f"### {new} − {old}\n")
        for model, (point, lo, hi) in per_model.items():
            print(f"- {model}: {point:+.3f} [{lo:+.3f}, {hi:+.3f}]")
        print(f"- mean over {len(pairs)} models: {pooled[0]:+.3f} [{pooled[1]:+.3f}, {pooled[2]:+.3f}]\n")

    print("## Mechanism firings per attempt\n")
    print("| Model | Condition | " + " | ".join(MECHANISMS) + " |")
    print("| --- | --- |" + " ---: |" * len(MECHANISMS))
    for model, c in data.items():
        for name in ["Harness", "ablation"]:
            if c[name] is None:
                continue
            rows = [a for s in c[name] for a in c[name][s]]
            print(f"| {model} | {name} | " + " | ".join(f"{sum(a['firings'].get(m, 0) for a in rows) / len(rows):.2f}" for m in MECHANISMS) + " |")

    print("\n## How Harness attempts end after the check before finishing fired\n")
    print("| Model | Attempts with the check | Full repair | Stopped again | Turn limit | Timeout |")
    print("| --- | ---: | ---: | ---: | ---: | ---: |")
    for model, c in data.items():
        if c["Harness"] is None:
            continue
        fired = [a for s in c["Harness"] for a in c["Harness"][s] if a["firings"].get("check_before_finishing", 0)]
        print(
            f"| {model} | {len(fired)} | {sum(a['full'] for a in fired)}"
            f" | {sum(a['termination'] == 'completed' and not a['full'] for a in fired)}"
            f" | {sum(a['termination'] == 'turn_limit' for a in fired)} | {sum(a['termination'] == 'timeout' for a in fired)} |"
        )

    print("\n## Criteria passed, readiness and other (question 4)\n")
    print("| Model | Condition | Readiness criteria | Other criteria |")
    print("| --- | --- | ---: | ---: |")
    for model, c in data.items():
        for name in ["Harness", "ablation"]:
            if c[name] is not None:
                print(f"| {model} | {name} | {criterion_rates(c[name], True):.3f} | {criterion_rates(c[name], False):.3f} |")

    print("\n## Fine-tuned adapters in the Harness, 8 validation scenarios\n")
    fine_tuning = fine_tuning_study()
    validation = fine_tuning.VALIDATION
    whole = fine_tuning.context_runs()
    print("| Model | Model weights | Agent | Attempts | Macro | Full | Early stops | Turn limit |")
    print("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for model, run in FINE_TUNED_HARNESS.items():
        conditions = {
            ("base", "prompt"): pool_runs(fine_tuning.RAW, whole[model]["base"], "prompt"),
            ("fine-tuned", "prompt"): pool_runs(fine_tuning.RAW, whole[model]["qwen"], "prompt"),
            ("base", "Harness"): data[model]["Harness"],
            ("fine-tuned", "Harness"): attempts(RAW / run, "harness") if run else None,
        }
        conditions = {k: {s: d[s] for s in validation} for k, d in conditions.items() if d is not None}
        for (weights, agent), d in conditions.items():
            s = summary(d)
            print(f"| {model} | {weights} | {agent} | {s['attempts']} | {s['macro']:.3f} | {s['full']} | {s['stopped']} | {s['limit']} |")
        both = conditions.get(("fine-tuned", "Harness"))
        if both:
            for other in [("fine-tuned", "prompt"), ("base", "Harness")]:
                per_model, _ = bootstrap({model: differences(both, conditions[other])}, rng)
                point, lo, hi = per_model[model]
                print(f"\n- {model}, fine-tuned + Harness − {' + '.join(other)}: {point:+.3f} [{lo:+.3f}, {hi:+.3f}]")
        print()


if __name__ == "__main__":
    main()
