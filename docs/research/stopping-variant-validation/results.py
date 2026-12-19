"""Tables of the stopping-variant validation (#28): each variant against its
model's whole-trajectory adapter on the 8 validation scenarios, and the
replacement rule fixed on 2026-12-03.

Run from the repository root:
    uv run --project finetune --locked python docs/research/stopping-variant-validation/results.py
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "fine-tuning"))
sys.path.insert(0, str(HERE.parent))
import results as fine_tuning  # noqa: E402
from analyze import compare  # noqa: E402

RAW = HERE / "raw" / "benchmark"
WHOLE_RAW = fine_tuning.RAW  # the whole-trajectory adapters' runs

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


def flip(difference):
    """whole − variant from analyze's variant − whole."""
    return -difference["mean"], -difference["ci_high"], -difference["ci_low"]


def main():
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
    whole_runs = {model: [(WHOLE_RAW / r, "prompt") for r in whole[model]["qwen"]] for model in VARIANT_RUNS}
    summaries = {}
    for variant in ("truncated", "continued"):
        arms = {
            model: ([(RAW / r, "prompt") for r in variants[variant]], whole_runs[model])
            for model, variants in VARIANT_RUNS.items()
            if variant in variants
        }
        summaries[variant] = compare(arms, fine_tuning.VALIDATION)[2]
    for model, name, _, _ in rows:
        s = summaries[name][model]
        if name == "truncated":
            target, reduction = "turn-limit endings", flip(s["turn_limit_difference"])
        else:
            target, reduction = "early stops", flip(s["unconfirmed_difference"])
        point, lo, hi = reduction
        d = s["macro_difference"]
        score, slo, shi = d["mean"], d["ci_low"], d["ci_high"]
        print(
            f"| {model} | {name} | {target} | {point:+.3f} [{lo:+.3f}, {hi:+.3f}]"
            f" | {score:+.3f} [{slo:+.3f}, {shi:+.3f}] |"
        )


if __name__ == "__main__":
    main()
