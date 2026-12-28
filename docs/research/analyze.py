"""The study scripts' only reader of benchmark runs: the benchmark's analyze
command, per model.

    from analyze import compare, describe
    per_model, mean, summaries = compare({model: (new_runs, old_runs)})
    summaries = describe({model: runs})

Runs are (run directory, condition) pairs; the runs of one arm are pooled. A
fine-tuned model counts as its base model, so that it pairs with the base.
Differences are paired per scenario with 95% bootstrap intervals over
scenarios (D-049). Each summary is analyze's summary.json entry (macro,
full_success, usage, scenarios, ...) plus "rows": its attempts as analyze
flattens them (attempts.jsonl). Attempts whose agent never ran (scenario setup
failed) belong to no model and are left out.

The scenarios argument selects the corpus directory relative to benchmark/.
Existing studies also pass a collection of scenario IDs to filter the default
corpus, or None to use all of it.
"""

import json
import subprocess
import tempfile
from functools import cache
from pathlib import Path

BENCHMARK = Path(__file__).resolve().parents[2] / "benchmark"
MODELS = {  # analyze's model label -> model
    "gemma-4-E2B-it-qat-UD-Q4_K_XL": "Gemma 4 E2B",
    "gemma-4-E4B-it-qat-UD-Q4_K_XL": "Gemma 4 E4B",
    "Qwen3.5-4B-Q4_K_M": "Qwen3.5 4B",
    "Qwen3.5-9B-Q4_K_M": "Qwen3.5 9B",
}


@cache
def binary():
    out = Path(tempfile.mkdtemp()) / "analyze"
    subprocess.run(["go", "build", "-o", out, "./cmd/analyze"], cwd=BENCHMARK, check=True)
    return out


def run(arms, scenarios="scenarios"):
    """analyze --by-model on arms {model: (runs, reference runs)}; returns
    {model: summary with rows} and the mean over models."""
    with tempfile.TemporaryDirectory() as tmp:
        results, out = Path(tmp) / "results", Path(tmp) / "out"
        results.mkdir()
        args = ["--by-model", "--base-model", "--results", results, "--out", out]
        if isinstance(scenarios, (str, Path)):
            args += ["--scenarios", scenarios]
        elif scenarios is not None:
            subset = Path(tmp) / "subset.txt"
            subset.write_text("\n".join(scenarios) + "\n")
            args += ["--subset", subset]
        for new, old in arms.values():
            for flag, runs in (("--condition", new), ("--reference", old)):
                for directory, condition in runs:
                    link = results / directory.name
                    if not link.exists():
                        link.symlink_to(directory.resolve())
                    args += [flag, f"{directory.name}/{condition}"]
        subprocess.run([binary(), *map(str, args)], cwd=BENCHMARK, check=True, stdout=subprocess.DEVNULL)
        summaries = {MODELS[s["label"]]: s for s in json.loads((out / "summary.json").read_text())}
        mean = json.loads((out / "model_mean.json").read_text())
        for line in (out / "attempts.jsonl").read_text().splitlines():
            row = json.loads(line)
            if row.get("model"):
                summaries[MODELS[row["model"]]].setdefault("rows", []).append(row)
    return summaries, mean


def interval(difference):
    return difference["mean"], difference["ci_low"], difference["ci_high"]


def compare(arms, scenarios="scenarios"):
    """arms: {model: (new runs, old runs)}. Returns {model: (point, lo, hi)},
    the mean over models as (point, lo, hi), and {model: summary}."""
    summaries, mean = run(arms, scenarios)
    per_model = {model: interval(s["macro_difference"]) for model, s in summaries.items()}
    return per_model, interval(mean["macro_difference"]), summaries


def describe(groups, scenarios="scenarios"):
    """groups: {model: runs}. Returns {model: summary} without a reference."""
    return run({model: (runs, []) for model, runs in groups.items()}, scenarios)[0]
