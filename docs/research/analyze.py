"""Paired score differences for the study scripts, from the benchmark's analyze
command: each model's macro difference and the mean over models, with 95%
bootstrap intervals over scenarios (D-049).

    from analyze import compare
    per_model, mean, summaries = compare({model: (new_runs, old_runs)})

Runs are (run directory, condition) pairs; the runs of one arm are pooled.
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


def interval(difference):
    return difference["mean"], difference["ci_low"], difference["ci_high"]


def compare(arms, scenarios=None):
    """arms: {model: (new runs, old runs)}. Returns {model: (point, lo, hi)},
    the mean over models as (point, lo, hi), and {model: analyze's summary},
    which also holds usage and the ending-share differences. A fine-tuned
    model counts as its base model, so that it pairs with the base; scenarios
    limits the comparison to those scenario IDs."""
    with tempfile.TemporaryDirectory() as tmp:
        results, out = Path(tmp) / "results", Path(tmp) / "out"
        results.mkdir()
        args = ["--by-model", "--base-model", "--results", results, "--out", out]
        if scenarios is not None:
            subset = Path(tmp) / "subset.txt"
            subset.write_text("\n".join(scenarios) + "\n")
            args += ["--subset", subset]
        for new, old in arms.values():
            for flag, runs in (("--condition", new), ("--reference", old)):
                for run, condition in runs:
                    link = results / run.name
                    if not link.exists():
                        link.symlink_to(run.resolve())
                    args += [flag, f"{run.name}/{condition}"]
        subprocess.run([binary(), *map(str, args)], cwd=BENCHMARK, check=True, stdout=subprocess.DEVNULL)
        summaries = {MODELS[s["label"]]: s for s in json.loads((out / "summary.json").read_text())}
        mean = json.loads((out / "model_mean.json").read_text())
    per_model = {model: interval(s["macro_difference"]) for model, s in summaries.items()}
    return per_model, interval(mean["macro_difference"]), summaries
