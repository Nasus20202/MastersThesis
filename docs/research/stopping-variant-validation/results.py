"""Tables of the stopping-variant validation (#28): each variant against its
model's whole-trajectory adapter on the 8 validation scenarios, and the
replacement rule fixed on 2026-12-03.

Run from the repository root:
    uv run --project finetune --locked python docs/research/stopping-variant-validation/results.py
"""

import json
import random
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "fine-tuning"))
import results as fine_tuning  # noqa: E402

RAW = HERE / "raw" / "benchmark"
WHOLE_RAW = fine_tuning.RAW  # the whole-trajectory adapters' runs
SEED, RESAMPLES = 0, 10_000

# model -> variant -> runs of this study (3 attempts per scenario each)
VARIANT_RUNS = {
    "Gemma 4 E2B": {
        "truncated": ["run-2026-12-03-22-49-15-319Z"],
        "continued": ["run-2026-12-04-00-58-48-832Z"],
    },
    "Gemma 4 E4B": {
        "truncated": ["run-2026-12-04-02-50-39-475Z", "run-2026-12-06-00-12-59-920Z"],
        "continued": ["run-2026-12-04-04-18-44-333Z"],
    },
    "Qwen3.5 4B": {
        "truncated": ["run-2026-12-05-21-57-55-772Z", "run-2026-12-05-22-01-30-254Z"],
    },
}


def load(raw, runs):
    """scenario -> attempts, as fine_tuning.attempts reads them. An attempt
    that failed before the agent ran (no agent record) keeps its score 0."""
    out = {s: [] for s in fine_tuning.VALIDATION}
    for run in runs:
        for scenario in fine_tuning.VALIDATION:
            for path in sorted((raw / run / scenario / "prompt").glob("0*.json")):
                attempt = json.loads(path.read_text())
                agent = attempt.get("agent", {})
                usage = agent.get("token_usage", {})
                out[scenario].append(
                    {
                        "score": attempt["grading"]["score"],
                        "full": attempt["grading"]["full_success"],
                        "turns": agent.get("turns", 0),
                        "termination": agent.get("termination", "setup_failure"),
                        "peak": usage.get("peak_context_tokens", 0),
                        "completion": usage.get("completion_tokens", 0),
                        "drafted": 0,
                        "accepted": 0,
                    }
                )
    return out


def per_scenario(data, value):
    return {s: statistics.mean(value(a) for a in rows) for s, rows in data.items() if rows}


def paired(new, old, value, rng):
    """Mean over scenarios of old − new for value, with a 95% bootstrap
    interval over the scenarios (D-049)."""
    a, b = per_scenario(old, value), per_scenario(new, value)
    diffs = [a[s] - b[s] for s in a if s in b]
    draws = sorted(
        statistics.mean(rng.choice(diffs) for _ in diffs) for _ in range(RESAMPLES)
    )
    return statistics.mean(diffs), draws[int(0.025 * RESAMPLES)], draws[int(0.975 * RESAMPLES) - 1]


def main():
    rng = random.Random(SEED)
    whole = fine_tuning.context_runs()
    print("| Model | Adapter | Runs | Attempts | Macro | Full | Turn limit | Early stops | Timeouts | Turns |")
    print("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    rows = []
    for model, variants in VARIANT_RUNS.items():
        old = load(WHOLE_RAW, whole[model]["qwen"])
        for name, data, runs in [("whole-trajectory", old, whole[model]["qwen"])] + [
            (variant, load(RAW, runs), runs) for variant, runs in variants.items()
        ]:
            s = fine_tuning.summary(data)
            print(
                f"| {model} | {name} | {len(runs)} | {s['attempts']} | {s['macro']:.3f} | {s['full']}"
                f" | {s['limit']} | {s['stopped']} | {s['timeout']} | {s['turns']:.1f} |"
            )
            if name != "whole-trajectory":
                rows.append((model, name, data, old))

    print("\nReplacement rule: target reduction and score difference, whole-trajectory − variant")
    print("| Model | Variant | Target | Reduction [95% CI] | Score, variant − whole [95% CI] |")
    print("| --- | --- | --- | --- | --- |")
    for model, name, new, old in rows:
        if name == "truncated":
            target, failed = "turn-limit endings", lambda a: a["termination"] == "turn_limit"
        else:
            target, failed = "early stops", lambda a: a["termination"] == "completed" and not a["full"]
        point, lo, hi = paired(new, old, failed, rng)
        score, slo, shi = paired(new, old, lambda a: -a["score"], rng)
        print(
            f"| {model} | {name} | {target} | {point:+.3f} [{lo:+.3f}, {hi:+.3f}]"
            f" | {score:+.3f} [{slo:+.3f}, {shi:+.3f}] |"
        )


if __name__ == "__main__":
    main()
