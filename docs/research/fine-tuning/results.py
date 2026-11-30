#!/usr/bin/env python3
"""Benchmark results of the fine-tuning study, as Markdown tables.

Reads the raw attempts under raw/benchmark/<run-id>/<scenario>/prompt/NNN.json.

1. Validation runs (8 scenarios, 3 attempts): per model (adapter and base), per
   scenario, and pooled over the four models; then the same without the
   attempts that ended on an HTTP 5xx answer of the inference endpoint.
2. Sweeps (46 scenarios, 1 attempt): per model, split into the 38 trained-on
   and the 8 validation scenarios, against the base sweep of the same model.
3. With --teacher deepseek-flash-data: the validation tables of the DeepSeek
   V4.1 Flash teacher's adapters, their difference to the Qwen3.5 9B teacher's
   adapters on the same scenarios, and the sweep tables of those adapters.
4. With --context 65536: the validation runs of all twelve conditions with a
   65,536-token window, both runs of each condition pooled: both teachers'
   tables, their difference, each condition against its 32,768-token run, and
   each condition's second run against its first.
5. With --details: writes gemma-4-e2b.md, gemma-4-e4b.md, qwen35-4b.md and
   qwen35-9b.md, the per-model tables behind the study (format them with
   `npm exec --no -- prettier --write` afterwards).

The paired bootstrap resamples the scenarios with replacement, as
benchmark/cmd/analyze does (10,000 draws, seed 1); the pooled difference is the
mean over the four models of each model's macro difference.

    python3 results.py [--teacher qwen35-9b-data|deepseek-flash-data] [--context 32768|65536] [--details] [--seed 1] [--resamples 10000]
"""

import argparse
import json
import random
import statistics
from pathlib import Path

RAW = Path(__file__).parent / "raw" / "benchmark"

VALIDATION = [
    "antiaffinity-unschedulable",
    "configmap-missing-key",
    "container-crash-loop",
    "dns-name-resolution",
    "hostpath-fsgroup",
    "missing-rbac-binding",
    "stale-image-ifnotpresent",
    "unschedulable-cpu-request",
]

# Validation runs: model -> (adapter runs, base runs) of the Qwen3.5 9B teacher.
QWEN_RUNS = {
    "Gemma 4 E2B": (["run-2026-11-26-11-23-19-500Z"], ["run-2026-11-26-10-55-41-090Z"]),
    "Gemma 4 E4B": (["run-2026-11-26-10-21-49-018Z"], ["run-2026-11-26-10-38-02-231Z"]),
    "Qwen3.5 4B": (["run-2026-11-26-13-54-10-398Z"], ["run-2026-11-26-12-44-57-945Z"]),
    "Qwen3.5 9B": (
        ["run-2026-11-26-15-50-36-767Z"],
        # the second run repeats antiaffinity-unschedulable, whose shard timed out waiting for the model
        ["run-2026-11-26-14-54-48-134Z", "run-2026-11-26-16-39-32-870Z"],
    ),
}

# The DeepSeek V4.1 Flash teacher's adapters, same scenarios and bases.
DEEPSEEK_ADAPTER_RUNS = {
    "Gemma 4 E2B": ["run-2026-11-27-02-51-29-827Z"],
    "Gemma 4 E4B": ["run-2026-11-27-00-57-17-891Z"],
    "Qwen3.5 4B": ["run-2026-11-27-02-15-34-812Z"],
    "Qwen3.5 9B": ["run-2026-11-27-04-00-17-183Z"],
}
DEEPSEEK_RUNS = {
    name: (DEEPSEEK_ADAPTER_RUNS[name], base) for name, (_, base) in QWEN_RUNS.items()
}
VALIDATION_RUNS = QWEN_RUNS


def attempts(runs, drop_server_errors=False, scenarios=VALIDATION):
    """scenario -> list of attempt dicts. Attempts that ended on an HTTP 5xx
    answer of the inference endpoint (not the model's doing) can be dropped."""
    out = {s: [] for s in scenarios}
    for run in runs:
        for scenario in scenarios:
            for path in sorted((RAW / run / scenario / "prompt").glob("0*.json")):
                attempt = json.loads(path.read_text())
                grading = attempt["grading"]
                agent = attempt["agent"]
                if drop_server_errors and agent.get("error", "").startswith(
                    "llama server returned 5"
                ):
                    continue
                timings = [
                    r["response"].get("timings", {}) for r in agent.get("responses", [])
                ]
                out[scenario].append(
                    {
                        "score": grading["score"],
                        "full": grading["full_success"],
                        "turns": agent.get("turns", 0),
                        "termination": agent.get("termination", ""),
                        "peak": agent.get("token_usage", {}).get(
                            "peak_context_tokens", 0
                        ),
                        "completion": agent.get("token_usage", {}).get(
                            "completion_tokens", 0
                        ),
                        "drafted": sum(t.get("draft_n", 0) for t in timings),
                        "accepted": sum(t.get("draft_n_accepted", 0) for t in timings),
                    }
                )
    return out


def scenario_means(data):
    return {
        s: statistics.mean(a["score"] for a in rows) for s, rows in data.items() if rows
    }


def scenario_differences(adapter, base):
    """Per scenario, the adapter's mean score minus the base's."""
    a, b = scenario_means(adapter), scenario_means(base)
    return [a[s] - b[s] for s in a if s in b]


def summary(data):
    rows = [a for s in data for a in data[s]]
    means = scenario_means(data)
    return {
        "attempts": len(rows),
        "macro": statistics.mean(means.values()),
        "full": sum(a["full"] for a in rows),
        "turns": statistics.mean(a["turns"] for a in rows),
        "peak": statistics.mean(a["peak"] for a in rows),
        "limit": sum(a["termination"] == "turn_limit" for a in rows),
        "timeout": sum(a["termination"] == "timeout" for a in rows),
        # generated tokens per agent turn
        "per_turn": sum(a["completion"] for a in rows)
        / max(1, sum(a["turns"] for a in rows)),
        "stopped": sum(a["termination"] == "completed" and not a["full"] for a in rows),
        "overflow": sum(
            a["termination"] in ("token_limit", "inference_error") for a in rows
        ),
        # accepted over drafted tokens of the multi-token-prediction head, over all responses
        "draft": sum(a["accepted"] for a in rows)
        / max(1, sum(a["drafted"] for a in rows)),
    }


def ci(values):
    values = sorted(values)
    return values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]


def bootstrap(pairs, rng, resamples):
    """Paired bootstrap of new minus old over scenarios, for each model of
    pairs = {model: (new, old)} and pooled over the models (the mean of each
    draw's model differences). Returns {model: (point, lo, hi)} and the pooled
    (point, lo, hi)."""
    diffs = {name: [] for name in pairs}
    pooled = []
    for _ in range(resamples):
        round_diffs = []
        for name, (new, old) in pairs.items():
            pool = scenario_differences(new, old)
            d = statistics.mean(rng.choice(pool) for _ in pool)
            diffs[name].append(d)
            round_diffs.append(d)
        pooled.append(statistics.mean(round_diffs))
    points = {
        name: statistics.mean(scenario_differences(new, old))
        for name, (new, old) in pairs.items()
    }
    per_model = {name: (points[name], *ci(diffs[name])) for name in pairs}
    return per_model, (statistics.mean(points.values()), *ci(pooled))


def print_differences(per_model, pooled):
    for name, (point, lo, hi) in per_model.items():
        print(f"| {name} | {point:+.3f} | [{lo:+.3f}, {hi:+.3f}] |")
    point, lo, hi = pooled
    print(f"| All four models, pooled | {point:+.3f} | [{lo:+.3f}, {hi:+.3f}] |")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--teacher",
        choices=("qwen35-9b-data", "deepseek-flash-data"),
        default="qwen35-9b-data",
    )
    parser.add_argument("--context", type=int, choices=(32768, 65536), default=32768)
    parser.add_argument(
        "--details", action="store_true", help="write one Markdown file per model"
    )
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--resamples", type=int, default=10000)
    args = parser.parse_args()
    rng = random.Random(args.seed)

    if args.details:
        details_report(args.seed, args.resamples)
        return

    if args.context == 65536:
        context_report(args.seed, args.resamples)
        return

    if args.teacher == "deepseek-flash-data":
        report(rng, args.resamples, False, DEEPSEEK_RUNS)
        print()
        teacher_report(random.Random(args.seed), args.resamples)
        print()
        sweep_report(random.Random(args.seed), args.resamples, DEEPSEEK_SWEEP_RUNS)
        print()
        sweep_teacher_report(random.Random(args.seed), args.resamples)
        return

    for drop in (False, True):
        report(rng, args.resamples, drop)
        if not drop:
            print()
            print(
                "Sensitivity: the same tables without the attempts that ended on an HTTP 5xx answer of the inference endpoint:"
            )
            print()
    print()
    sweep_report(
        random.Random(args.seed),
        args.resamples,
        QWEN_SWEEP_RUNS,
        UNTRAINED_BY_QWEN_TEACHER,
    )


def report(rng, resamples, drop, runs=None):
    runs = runs or VALIDATION_RUNS
    data = {
        name: (attempts(a, drop), attempts(b, drop)) for name, (a, b) in runs.items()
    }

    print(
        "| Model | Arm | Attempts | Macro score | Full success | Mean turns | Turn limit | Stopped without full success | Context or server error | Timed out | Mean peak context | Tokens per turn | Draft acceptance |"
    )
    print(
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    )
    for name, (adapter, base) in data.items():
        for arm, d in (("adapter", adapter), ("base", base)):
            s = summary(d)
            print(
                f"| {name} | {arm} | {s['attempts']} | {s['macro']:.3f} | {s['full']}/{s['attempts']} | "
                f"{s['turns']:.1f} | {s['limit']} | {s['stopped']} | {s['overflow']} | {s['timeout']} | {s['peak']:,.0f} | "
                f"{s['per_turn']:.0f} | {s['draft']:.3f} |"
            )

    print()
    print("| Model | Adapter minus base | 95% CI |")
    print("| --- | ---: | --- |")
    print_differences(*bootstrap(data, rng, resamples))

    print()
    print("Mean score per scenario, base → adapter, over all attempts:")
    print()
    print("| Scenario | " + " | ".join(data) + " |")
    print("| --- | " + " | ".join("---:" for _ in data) + " |")
    for s in VALIDATION:
        cells = []
        for adapter, base in data.values():
            a, b = scenario_means(adapter)[s], scenario_means(base)[s]
            cells.append(f"{b:.2f} → {a:.2f}")
        print(f"| {s} | " + " | ".join(cells) + " |")


def teacher_report(rng, resamples, pairs=None):
    """DeepSeek-teacher adapter minus Qwen-teacher adapter, per model and pooled."""
    pairs = pairs or {
        name: (attempts(DEEPSEEK_ADAPTER_RUNS[name]), attempts(QWEN_RUNS[name][0]))
        for name in QWEN_RUNS
    }
    print("| Model | DeepSeek minus Qwen3.5 9B teacher | 95% CI |")
    print("| --- | ---: | --- |")
    print_differences(*bootstrap(pairs, rng, resamples))


def sweep_teacher_report(rng, resamples):
    """DeepSeek-teacher adapter minus Qwen-teacher adapter on the sweeps. The
    trained-on group leaves out the scenario the Qwen teacher has no data for."""
    every = scenarios_of(next(iter(DEEPSEEK_SWEEP_RUNS.values())))
    groups = {
        "37 trained-on by both": [
            s for s in every if s not in VALIDATION and s != UNTRAINED_BY_QWEN_TEACHER
        ],
        "8 validation, one attempt": VALIDATION,
    }
    print("| Model | Scenarios | DeepSeek minus Qwen3.5 9B teacher | 95% CI |")
    print("| --- | --- | ---: | --- |")
    draws = {group: {} for group in groups}
    points = {group: [] for group in groups}
    for name, deepseek_run in DEEPSEEK_SWEEP_RUNS.items():
        for group, scen in groups.items():
            pool = scenario_differences(
                attempts([deepseek_run], scenarios=scen),
                attempts([QWEN_SWEEP_RUNS[name]], scenarios=scen),
            )
            draws[group][name] = [
                statistics.mean(rng.choice(pool) for _ in pool)
                for _ in range(resamples)
            ]
            points[group].append(statistics.mean(pool))
            lo, hi = ci(draws[group][name])
            print(
                f"| {name} | {group} | {statistics.mean(pool):+.3f} | [{lo:+.3f}, {hi:+.3f}] |"
            )
    for group in groups:
        pooled = [statistics.mean(d) for d in zip(*draws[group].values())]
        lo, hi = ci(pooled)
        print(
            f"| All four models, pooled | {group} | {statistics.mean(points[group]):+.3f} | [{lo:+.3f}, {hi:+.3f}] |"
        )


# Sweeps (46 scenarios, 1 attempt). The base sweeps serve both teachers' adapters.
BASE_SWEEP_RUNS = {
    "Gemma 4 E2B": "run-2026-11-28-03-02-06-835Z",
    "Gemma 4 E4B": "run-2026-11-26-08-39-29-198Z",
    "Qwen3.5 4B": "run-2026-11-28-08-01-55-125Z",
    "Qwen3.5 9B": "run-2026-11-28-08-50-19-962Z",
}
QWEN_SWEEP_RUNS = {
    "Gemma 4 E2B": "run-2026-11-26-09-10-02-271Z",
    "Gemma 4 E4B": "run-2026-11-26-08-04-10-096Z",
    "Qwen3.5 4B": "run-2026-11-26-17-55-55-486Z",
    "Qwen3.5 9B": "run-2026-11-26-18-54-30-234Z",
}
DEEPSEEK_SWEEP_RUNS = {
    "Gemma 4 E2B": "run-2026-11-28-02-35-38-738Z",
    "Gemma 4 E4B": "run-2026-11-28-01-51-06-597Z",
    "Qwen3.5 4B": "run-2026-11-28-05-23-34-958Z",
    "Qwen3.5 9B": "run-2026-11-28-06-58-36-772Z",
}

# The Qwen3.5 9B teacher has no trajectory on readonly-rootfs, so its adapters
# trained on 37 of the 38 (training-dataset study); DeepSeek covers all 38.
UNTRAINED_BY_QWEN_TEACHER = "readonly-rootfs"


def scenarios_of(run):
    return sorted(p.parent.parent.name for p in (RAW / run).glob("*/prompt/0*.json"))


def sweep_report(rng, resamples, adapter_runs, untrained=None):
    every = scenarios_of(next(iter(adapter_runs.values())))
    trained = [s for s in every if s not in VALIDATION]
    groups = {"all 46": every, "38 trained-on": trained, "8 validation": VALIDATION}
    data = {
        name: {
            group: (
                attempts([a], scenarios=scen),
                attempts([b], scenarios=scen) if b else None,
            )
            for group, scen in groups.items()
        }
        for name, a in adapter_runs.items()
        for b in [BASE_SWEEP_RUNS[name]]
    }

    print(
        "| Model | Scenarios | Arm | Macro score | Full success | Mean turns | Turn limit | Stopped without full success | Context or server error | Mean peak context | Draft acceptance |"
    )
    print("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for name, by_group in data.items():
        for group, (adapter, base) in by_group.items():
            for arm, d in (("adapter", adapter), ("base", base)):
                if d is None:
                    continue
                s = summary(d)
                print(
                    f"| {name} | {group} | {arm} | {s['macro']:.3f} | {s['full']}/{s['attempts']} | "
                    f"{s['turns']:.1f} | {s['limit']} | {s['stopped']} | {s['overflow']} | {s['peak']:,.0f} | {s['draft']:.3f} |"
                )

    print()
    print(
        "| Model | Scenarios | Adapter minus base | 95% CI | Higher / equal / lower |"
    )
    print("| --- | --- | ---: | --- | --- |")
    draws = {group: {} for group in groups}
    points = {group: [] for group in groups}
    for name, by_group in data.items():
        for group, (adapter, base) in by_group.items():
            pool = scenario_differences(adapter, base)
            draws[group][name] = [
                statistics.mean(rng.choice(pool) for _ in pool)
                for _ in range(resamples)
            ]
            points[group].append(statistics.mean(pool))
            lo, hi = ci(draws[group][name])
            counts = f"{sum(d > 0 for d in pool)} / {sum(d == 0 for d in pool)} / {sum(d < 0 for d in pool)}"
            print(
                f"| {name} | {group} | {statistics.mean(pool):+.3f} | [{lo:+.3f}, {hi:+.3f}] | {counts} |"
            )
    for group in groups:
        pooled = [statistics.mean(d) for d in zip(*draws[group].values())]
        lo, hi = ci(pooled)
        print(
            f"| All four models, pooled | {group} | {statistics.mean(points[group]):+.3f} | [{lo:+.3f}, {hi:+.3f}] | |"
        )

    print()
    print("Score per scenario (one attempt; base → adapter where a base sweep exists):")
    print()
    print("| Scenario | " + " | ".join(data) + " |")
    print("| --- | " + " | ".join("---:" for _ in data) + " |")
    for s in trained + VALIDATION:
        cells = []
        for by_group in data.values():
            adapter, base = by_group["all 46"]
            a = scenario_means(adapter)[s]
            cells.append(
                f"{scenario_means(base)[s]:.2f} → {a:.2f}" if base else f"{a:.2f}"
            )
        mark = (
            " (validation)"
            if s in VALIDATION
            else " (no teacher data)"
            if s == untrained
            else ""
        )
        print(f"| {s}{mark} | " + " | ".join(cells) + " |")


# The validation runs repeated with a 65,536-token window and half the server
# slots (.github/kis/config.toml), the same 8 scenarios and 3 attempts. None:
# not run yet; tables leave out a model whose runs they need are missing.
CONTEXT_RUNS = {
    "Gemma 4 E2B": {
        "base": ["run-2026-11-30-00-07-11-584Z"],
        "qwen": ["run-2026-11-29-21-32-50-054Z"],
        # the second run repeats the 3 scenarios whose setup failed in the first
        "deepseek": ["run-2026-11-29-11-59-03-559Z", "run-2026-11-29-16-47-15-026Z"],
    },
    "Gemma 4 E4B": {
        "base": ["run-2026-11-28-13-46-03-844Z"],
        "qwen": ["run-2026-11-29-22-09-48-235Z"],
        "deepseek": ["run-2026-11-28-10-45-01-487Z"],
    },
    "Qwen3.5 4B": {
        "base": ["run-2026-11-29-22-59-59-377Z"],
        "qwen": ["run-2026-11-29-17-47-41-690Z"],
        # the second run repeats the 3 scenarios whose setup failed in the first
        "deepseek": ["run-2026-11-29-11-18-58-394Z", "run-2026-11-29-14-54-57-868Z"],
    },
    "Qwen3.5 9B": {
        "base": ["run-2026-11-29-23-50-53-037Z"],
        "qwen": ["run-2026-11-29-20-49-37-711Z"],
        "deepseek": ["run-2026-11-29-16-17-40-742Z"],
    },
}


# A second pass of the same 64K conditions, 3 more attempts each, run after the
# first pass was complete. The tables pool both passes; second_pass_report
# compares them. None: not run yet.
CONTEXT_SECOND_RUNS = {
    "Gemma 4 E2B": {
        "base": ["run-2026-11-30-08-31-45-316Z"],
        "qwen": ["run-2026-11-30-01-44-39-175Z"],
        "deepseek": ["run-2026-11-30-02-21-23-921Z"],
    },
    "Gemma 4 E4B": {
        "base": ["run-2026-11-30-10-40-47-975Z"],
        "qwen": ["run-2026-11-30-02-53-09-137Z"],
        "deepseek": ["run-2026-11-30-03-49-59-544Z"],
    },
    "Qwen3.5 4B": {
        "base": ["run-2026-11-30-12-57-03-134Z"],
        "qwen": ["run-2026-11-30-01-06-41-612Z"],
        "deepseek": ["run-2026-11-30-05-25-03-076Z"],
    },
    "Qwen3.5 9B": {
        "base": ["run-2026-11-30-17-22-35-080Z"],
        "qwen": ["run-2026-11-30-06-50-44-909Z"],
        "deepseek": ["run-2026-11-30-08-13-48-234Z"],
    },
}


def context_runs():
    """Both 64K passes, pooled per condition."""
    return {
        name: {
            arm: (runs or []) + (CONTEXT_SECOND_RUNS[name][arm] or []) or None
            for arm, runs in arms.items()
        }
        for name, arms in CONTEXT_RUNS.items()
    }


def context_report(seed, resamples):
    pooled = context_runs()
    for teacher in ("qwen", "deepseek"):
        runs = {
            name: (r[teacher], r["base"])
            for name, r in pooled.items()
            if r[teacher] and r["base"]
        }
        if runs:
            print(f"Validation, {teacher} teacher's adapters, 65,536-token window:")
            print()
            report(random.Random(seed), resamples, False, runs)
            print()
    pairs = {
        name: (attempts(r["deepseek"]), attempts(r["qwen"]))
        for name, r in pooled.items()
        if r["deepseek"] and r["qwen"]
    }
    if pairs:
        print("DeepSeek minus Qwen3.5 9B teacher, 65,536-token window:")
        print()
        teacher_report(random.Random(seed), resamples, pairs)
        print()
    retest_report(seed, resamples)
    print()
    second_pass_report(seed, resamples)


def paired_row(new, old, seed, resamples):
    """Mean per-scenario difference of new minus old, its bootstrap interval
    (restarted from the seed) and the scenarios that moved by 1/3 or more."""
    pool = scenario_differences(new, old)
    rng = random.Random(seed)
    draws = [statistics.mean(rng.choice(pool) for _ in pool) for _ in range(resamples)]
    lo, hi = ci(draws)
    return statistics.mean(pool), lo, hi, sum(abs(d) > 0.33 for d in pool), len(pool)


def second_pass_report(seed, resamples):
    """The second 64K pass against the first, per condition: the same
    measurement repeated with nothing changed."""
    print("Second 64K pass minus first, same condition:")
    print()
    print(
        "| Model | Arm | Macro score, first | Macro score, second | Second minus first | 95% CI | Scenarios moved by ≥ 1/3 |"
    )
    print("| --- | --- | ---: | ---: | ---: | --- | ---: |")
    for name, arms in CONTEXT_SECOND_RUNS.items():
        for arm, runs in arms.items():
            if not runs or not CONTEXT_RUNS[name][arm]:
                continue
            first, second = attempts(CONTEXT_RUNS[name][arm]), attempts(runs)
            diff, lo, hi, moved, n = paired_row(second, first, seed, resamples)
            print(
                f"| {name} | {arm} | {summary(first)['macro']:.3f} | {summary(second)['macro']:.3f} | "
                f"{diff:+.3f} | [{lo:+.3f}, {hi:+.3f}] | {moved} of {n} |"
            )


def retest_report(seed, resamples):
    """Each condition's 65,536-token run against its 32,768-token run. The bases
    never reach 32,768 tokens, so their difference is a repeat of the same
    measurement. Each row restarts the bootstrap from the seed, so its interval
    does not change when other conditions are added."""
    earlier = {
        name: {
            "base": QWEN_RUNS[name][1],
            "qwen": QWEN_RUNS[name][0],
            "deepseek": DEEPSEEK_ADAPTER_RUNS[name],
        }
        for name in QWEN_RUNS
    }
    print(
        "| Model | Arm | Macro score, 32K | Macro score, 64K | 64K minus 32K | 95% CI | Scenarios moved by ≥ 1/3 | Context or server error, 32K → 64K | Timed out, 32K → 64K | Mean turns, 32K → 64K | Max peak context, 32K → 64K |"
    )
    print("| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |")
    for name, arms in context_runs().items():
        for arm in ("base", "qwen", "deepseek"):
            if not arms[arm]:
                continue
            old = attempts(earlier[name][arm])
            new = attempts(arms[arm])
            diff, lo, hi, moved, n = paired_row(new, old, seed, resamples)
            so, sn = summary(old), summary(new)
            peak = [
                max(a["peak"] for rows in d.values() for a in rows) for d in (old, new)
            ]
            print(
                f"| {name} | {arm} | {so['macro']:.3f} | {sn['macro']:.3f} | {diff:+.3f} | "
                f"[{lo:+.3f}, {hi:+.3f}] | {moved} of {n} | {so['overflow']} → {sn['overflow']} | "
                f"{so['timeout']} → {sn['timeout']} | {so['turns']:.1f} → {sn['turns']:.1f} | {peak[0]:,} → {peak[1]:,} |"
            )


# --details: one Markdown file per model with the tables behind the study.
DETAIL_FILES = {
    "Gemma 4 E2B": "gemma-4-e2b.md",
    "Gemma 4 E4B": "gemma-4-e4b.md",
    "Qwen3.5 4B": "qwen35-4b.md",
    "Qwen3.5 9B": "qwen35-9b.md",
}
ARMS = {"base": "Base", "qwen": "Qwen3.5 9B teacher", "deepseek": "DeepSeek teacher"}


def interval(point, lo, hi):
    return f"{point:+.3f} ({lo:+.3f} to {hi:+.3f})".replace("-", "−")


def details_report(seed, resamples):
    """Write one file per model: its validation tables at 65,536 tokens (both
    runs pooled), each run separately, the 32,768-token run, and the trained-on
    sweep per scenario. The intervals come from the same bootstraps as the
    --context 65536 tables, so they match the study."""
    pooled = context_runs()
    data = {
        name: {arm: attempts(runs) for arm, runs in arms.items()}
        for name, arms in pooled.items()
    }
    compare = {
        "Qwen3.5 9B teacher minus base": ("qwen", "base"),
        "DeepSeek teacher minus base": ("deepseek", "base"),
        "DeepSeek minus Qwen3.5 9B teacher": ("deepseek", "qwen"),
    }
    differences = {
        label: bootstrap(
            {name: (d[new], d[old]) for name, d in data.items()},
            random.Random(seed),
            resamples,
        )[0]
        for label, (new, old) in compare.items()
    }
    earlier = {
        name: {
            "base": QWEN_RUNS[name][1],
            "qwen": QWEN_RUNS[name][0],
            "deepseek": DEEPSEEK_ADAPTER_RUNS[name],
        }
        for name in QWEN_RUNS
    }
    sweeps = {
        "base": BASE_SWEEP_RUNS,
        "qwen": QWEN_SWEEP_RUNS,
        "deepseek": DEEPSEEK_SWEEP_RUNS,
    }
    for name, arms in data.items():
        out = [
            f"# Fine-tuning details: {name}",
            "",
            f"Tables behind the [fine-tuning study](README.md) for {name}, written by",
            "`python3 results.py --details`. The study holds the method and the",
            "analysis; intervals are 95% paired bootstraps over scenarios (10,000",
            "draws, seed 1).",
            "",
            "## Unseen scenarios",
            "",
            "8 validation scenarios, 65,536-token window, two runs of 3 attempts per",
            "scenario pooled.",
            "",
            "| Arm | Macro score | Full success | Mean turns | Turn limit | Stopped early | Timed out | Mean peak context | Tokens per turn | Draft acceptance |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
        for arm, label in ARMS.items():
            m = summary(arms[arm])
            out.append(
                f"| {label} | {m['macro']:.3f} | {m['full']}/{m['attempts']} | {m['turns']:.1f} | "
                f"{m['limit']}/{m['attempts']} | {m['stopped']}/{m['attempts']} | {m['timeout']}/{m['attempts']} | "
                f"{m['peak']:,.0f} | {m['per_turn']:.0f} | {m['draft']:.3f} |"
            )
        out += ["", "| Difference | Macro score |", "| --- | ---: |"]
        for label in compare:
            out.append(f"| {label} | {interval(*differences[label][name])} |")
        out += [
            "",
            "Mean score per scenario, full repairs out of attempts in brackets:",
            "",
            "| Scenario | " + " | ".join(ARMS.values()) + " |",
            "| --- | " + " | ".join("---:" for _ in ARMS) + " |",
        ]
        for scenario in VALIDATION:
            cells = []
            for arm in ARMS:
                rows = arms[arm][scenario]
                cells.append(
                    f"{statistics.mean(a['score'] for a in rows):.2f} ({sum(a['full'] for a in rows)}/{len(rows)})"
                )
            out.append(f"| {scenario.split('/')[-1]} | " + " | ".join(cells) + " |")
        out += [
            "",
            "## Run to run",
            "",
            "Each 65,536-token run on its own, and the earlier single run with a",
            "32,768-token window. Second minus first repeats one measurement with",
            "nothing changed.",
            "",
            "| Arm | 32K run | First 64K run | Second 64K run | Second minus first |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
        for arm, label in ARMS.items():
            old = attempts(earlier[name][arm])
            first = attempts(CONTEXT_RUNS[name][arm])
            second = attempts(CONTEXT_SECOND_RUNS[name][arm])
            diff, lo, hi, _, _ = paired_row(second, first, seed, resamples)
            out.append(
                f"| {label} | {summary(old)['macro']:.3f} | {summary(first)['macro']:.3f} | "
                f"{summary(second)['macro']:.3f} | {interval(diff, lo, hi)} |"
            )
        trained = [s for s in scenarios_of(sweeps["base"][name]) if s not in VALIDATION]
        sweep = {
            arm: scenario_means(attempts([runs[name]], scenarios=trained))
            for arm, runs in sweeps.items()
        }
        out += [
            "",
            "## Trained-on scenarios",
            "",
            "One attempt per scenario, 32,768-token window. The Qwen3.5 9B teacher has",
            f"no trajectory on `{UNTRAINED_BY_QWEN_TEACHER}`.",
            "",
            "| Scenario | " + " | ".join(ARMS.values()) + " |",
            "| --- | " + " | ".join("---:" for _ in ARMS) + " |",
        ]
        for scenario in trained:
            out.append(
                f"| {scenario.split('/')[-1]} | "
                + " | ".join(f"{sweep[arm][scenario]:.2f}" for arm in ARMS)
                + " |"
            )
        out.append(
            "| Macro score | "
            + " | ".join(f"{statistics.mean(sweep[arm].values()):.3f}" for arm in ARMS)
            + " |"
        )
        (Path(__file__).parent / DETAIL_FILES[name]).write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
