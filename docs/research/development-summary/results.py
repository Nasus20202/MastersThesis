# /// script
# requires-python = ">=3.12"
# dependencies = ["matplotlib"]
# ///
"""Tables and figures of the development summary: every adaptation method against its
reference, on the evidence of three studies, with score, tool calls, tokens
and time per attempt.

Run from the repository root (uv installs matplotlib for the figures, Go runs
the benchmark's analyze command):
    uv run docs/research/development-summary/results.py

Every score difference and interval comes from the benchmark's analyze command
(../analyze.py); this script prints its tables and draws the figures.
"""

import importlib.util
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH))
from analyze import MODELS as LABELS, compare  # noqa: E402

SUITE = RESEARCH / "kaggle-development-suite" / "raw"
IMG = HERE / "img"
MODELS = list(LABELS.values())
# Development suite: the three repeats where they exist, else the single run.
SUITE_RUNS = {
    "Gemma 4 E2B": SUITE / "gemma-4-e2b" / "run-2026-10-10-00-59-11-464Z",
    "Gemma 4 E4B": SUITE / "repeats" / "gemma-4-e4b" / "run-2026-10-10-21-20-09-596Z",
    "Qwen3.5 4B": SUITE / "qwen35-4b" / "run-2026-10-10-07-29-56-565Z",
    "Qwen3.5 9B": SUITE / "repeats" / "qwen35-9b" / "run-2026-10-11-06-23-49-773Z",
}


def study(name):
    """Another study's results.py, for its run IDs."""
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), RESEARCH / name / "results.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def usage(u):
    """Means per attempt from analyze's usage."""
    return {
        "attempts": u["attempts"],
        "calls": u["tool_calls"],
        "tokens": u["prompt_tokens"] + u["completion_tokens"],
        "seconds": u["seconds"],
    }


def comparison(arms, scenarios=None):
    """{model: row} and the mean over models, for arms {model: (method runs,
    reference runs)} with runs as (run directory, condition)."""
    _, mean, summaries = compare(arms, scenarios)
    rows = {}
    for model in MODELS:
        s = summaries[model]
        d = s["macro_difference"]
        rows[model] = {
            "reference": s["macro"] - d["mean"],
            "method": s["macro"],
            "difference": (d["mean"], d["ci_low"], d["ci_high"]),
            "usage": (usage(s["reference_usage"]), usage(s["usage"])),
        }
    return rows, mean


def all_comparisons():
    out = {}
    for new, old, name in (
        ("prompt", "baseline", "Prompt − baseline"),
        ("skill", "prompt", "Skill − prompt"),
        ("rag", "prompt", "RAG − prompt"),
    ):
        out[name] = comparison({m: ([(run, new)], [(run, old)]) for m, run in SUITE_RUNS.items()})
    h = study("harness-development-evaluation")
    out["Harness − ablation"] = comparison(
        {m: ([(h.RAW / harness, "harness")], [(h.RAW / ablation, "harness")]) for m, (harness, ablation, _) in h.RUNS.items()},
    )
    f = study("fine-tuning")
    out["Fine-tuning − base"] = comparison(
        {m: ([(f.RAW / r, "prompt") for r in arms["qwen"]], [(f.RAW / r, "prompt") for r in arms["base"]]) for m, arms in f.context_runs().items()}
    )
    return out


def qwen_turn_limits():
    """Qwen attempts under prompt, skill and RAG that ended at the turn limit,
    and how many of them had already fully repaired the cluster."""
    ended = full = 0
    for model in ("Qwen3.5 4B", "Qwen3.5 9B"):
        for condition in ("prompt", "skill", "rag"):
            for path in SUITE_RUNS[model].glob(f"*/{condition}/0*.json"):
                attempt = json.loads(path.read_text())
                if attempt["agent"].get("termination") == "turn_limit":
                    ended += 1
                    full += attempt["grading"]["full_success"]
    return full, ended


def pct(new, old):
    return f"{(new / old - 1) * 100:+.0f}%"


COLORS = {
    "Prompt − baseline": "#3f6fa8",
    "Skill − prompt": "#2b9a8a",
    "RAG − prompt": "#8a6bb0",
    "Harness − ablation": "#d0832f",
    "Fine-tuning − base": "#c4473f",
}
# figure file, reference label, method label
FIGURES = {
    "Prompt − baseline": ("prompt.png", "baseline", "prompt"),
    "Skill − prompt": ("skill.png", "prompt", "skill"),
    "RAG − prompt": ("rag.png", "prompt", "RAG"),
    "Harness − ablation": ("harness.png", "Harness with mechanisms off", "Harness"),
    "Fine-tuning − base": ("fine-tuning.png", "base model", "fine-tuned model"),
}
GREY, MUTED = "#bdbdbd", "#5f5f5f"


def clear(difference):
    """The interval excludes zero, at the three decimals the tables print."""
    return round(difference[1], 3) > 0 or round(difference[2], 3) < 0


def signed(x, digits=2):
    return ("−" if x < 0 else "+" if x > 0 else "") + f"{abs(x):.{digits}f}"


def method_figure(plt, name, rows):
    """One row per model: score bars, the difference's interval, the difference,
    tool calls and processed tokens per attempt, reference → method."""
    path, ref_label, new_label = FIGURES[name]
    color = COLORS[name]
    fig = plt.figure(figsize=(9, 2.75))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, 100)
    ax.set_ylim(-1.75, 5.1)
    ax.axis("off")
    bar0, bar_w = 14, 20  # score 0..1
    ci0, ci_w, lo, hi = 40, 17, -0.2, 0.5
    cx = lambda v: ci0 + (v - lo) / (hi - lo) * ci_w
    top = 4.55
    for x, text, ha in [(1, "Model", "left"), (bar0, "Score", "left"), (ci0, "Score difference", "left"),
                        (85, "Tool calls", "right"), (99, "Tokens", "right")]:
        ax.text(x, top, text, ha=ha, va="center", fontsize=9, fontweight="bold")
    ax.plot([0.5, 99.5], [5.0, 5.0], color="black", lw=1)
    ax.plot([0.5, 99.5], [4.1, 4.1], color="black", lw=0.5)
    ax.plot([0.5, 99.5], [-0.15, -0.15], color="black", lw=0.5)
    ax.plot([cx(0), cx(0)], [-0.1, 4.0], color="black", lw=0.6)
    for t in (-0.2, 0, 0.2, 0.4):
        ax.text(cx(t), -0.45, signed(t, 1), ha="center", va="center", fontsize=7, color=MUTED)
    for i, model in enumerate(MODELS):
        y = 3.5 - i
        r = rows[model]
        d = r["difference"]
        old, new = r["usage"]
        ax.text(1, y, model, va="center", fontsize=8.5)
        for v, c, dy in ((r["reference"], GREY, 0.17), (r["method"], color, -0.17)):
            ax.add_patch(plt.Rectangle((bar0, y + dy - 0.14), bar_w, 0.28, color="#f0f0f0", lw=0))
            ax.add_patch(plt.Rectangle((bar0, y + dy - 0.14), v * bar_w, 0.28, color=c, lw=0))
            ax.text(bar0 + v * bar_w + 0.6, y + dy, f"{v:.2f}", va="center", fontsize=7, color=MUTED)
        ax.plot([cx(d[1]), cx(d[2])], [y, y], color=color, lw=1.8, alpha=0.8, solid_capstyle="butt")
        ax.plot(cx(d[0]), y, "o", ms=6.5, color=color, mfc=color if clear(d) else "white", mew=1.2)
        rel = r["method"] / r["reference"] - 1
        ax.text(60, y + 0.15, f"{signed(d[0])} ({rel * 100:+.0f}%)".replace("-", "−"),
                va="center", fontsize=8.5, fontweight="bold" if clear(d) else "normal")
        ax.text(60, y - 0.2, f"[{signed(d[1])}; {signed(d[2])}]", va="center", fontsize=7, color=MUTED)
        for x, a, b, fmt in ((85, old["calls"], new["calls"], "{:.1f}"), (99, old["tokens"] / 1000, new["tokens"] / 1000, "{:.0f}K")):
            ax.text(x, y + 0.15, f"{fmt.format(a)} → {fmt.format(b)}", ha="right", va="center", fontsize=8.5)
            ax.text(x, y - 0.2, f"{(b / a - 1) * 100:+.0f}%".replace("-", "−"), ha="right", va="center", fontsize=7, color=MUTED)
    seconds = statistics.mean(rows[m]["usage"][1]["seconds"] / rows[m]["usage"][0]["seconds"] - 1 for m in MODELS)
    ax.text(99, -0.45, f"time {seconds * 100:+.0f}%".replace("-", "−"), ha="right", va="center", fontsize=8, color=MUTED)
    for k, (label, c) in enumerate(((ref_label, GREY), (new_label, color))):
        x = 1 + k * 22
        ax.add_patch(plt.Rectangle((x, -1.35), 1.2, 0.3, color=c, lw=0))
        ax.text(x + 1.8, -1.2, label, va="center", fontsize=7.5, color=MUTED)
    fig.savefig(IMG / path, dpi=200)
    plt.close(fig)


def figures(comparisons):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    IMG.mkdir(exist_ok=True)
    for name, (rows, _) in comparisons.items():
        method_figure(plt, name, rows)

    # Score difference against extra tool calls, one point per model and method.
    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    for name, (rows, _) in comparisons.items():
        for model in MODELS:
            old, new = rows[model]["usage"]
            d = rows[model]["difference"]
            x = new["calls"] - old["calls"]
            ax.plot(x, d[0], "o", ms=7, color=COLORS[name], mfc=COLORS[name] if clear(d) else "white")
            if name.startswith("Fine") or (name.startswith("Harness") and clear(d)):
                ax.annotate(model.split()[-1], (x, d[0]), xytext=(5, -10 if model.endswith("9B") else 3), textcoords="offset points", fontsize=7)
    for name, color in COLORS.items():
        ax.plot([], [], "o", color=color, label=name.split(" − ")[0])
    ax.axhline(0, color="black", lw=0.7)
    ax.axvline(0, color="black", lw=0.7)
    ax.set_xlabel("extra tool calls per attempt")
    ax.set_ylabel("score difference")
    ax.legend(fontsize=7, frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(IMG / "cost.png", dpi=150)
    plt.close(fig)


def main():
    comparisons = all_comparisons()
    figures(comparisons)

    print("## Score\n")
    print("| Comparison | Model | Attempts | Reference | Method | Difference [95% CI] | Relative |")
    print("| --- | --- | ---: | ---: | ---: | --- | ---: |")
    for name, (rows, (p, lo, hi)) in comparisons.items():
        for model in MODELS:
            r = rows[model]
            d, dl, dh = r["difference"]
            print(
                f"| {name} | {model} | {r['usage'][1]['attempts']} | {r['reference']:.3f} | {r['method']:.3f}"
                f" | {d:+.3f} [{dl:+.3f}, {dh:+.3f}] | {pct(r['method'], r['reference'])} |"
            )
        ref = statistics.mean(rows[m]["reference"] for m in MODELS)
        new = statistics.mean(rows[m]["method"] for m in MODELS)
        print(f"| {name} | mean over models | | {ref:.3f} | {new:.3f} | {p:+.3f} [{lo:+.3f}, {hi:+.3f}] | {pct(new, ref)} |")

    print("\n## Cost per attempt (reference → method)\n")
    print("| Comparison | Model | Tool calls | Processed tokens | Seconds |")
    print("| --- | --- | --- | --- | --- |")
    for name, (rows, _) in comparisons.items():
        for model in MODELS:
            old, new = rows[model]["usage"]
            print(
                f"| {name} | {model} | {old['calls']:.1f} → {new['calls']:.1f} ({pct(new['calls'], old['calls'])})"
                f" | {old['tokens'] / 1000:,.0f}K → {new['tokens'] / 1000:,.0f}K ({pct(new['tokens'], old['tokens'])})"
                f" | {old['seconds']:.0f} → {new['seconds']:.0f} ({pct(new['seconds'], old['seconds'])}) |"
            )
        mean = lambda i, k: statistics.mean(rows[m]["usage"][i][k] for m in MODELS)
        seconds = statistics.mean(rows[m]["usage"][1]["seconds"] / rows[m]["usage"][0]["seconds"] - 1 for m in MODELS)
        print(
            f"| {name} | mean over models | {mean(0, 'calls'):.1f} → {mean(1, 'calls'):.1f} ({pct(mean(1, 'calls'), mean(0, 'calls'))})"
            f" | {mean(0, 'tokens') / 1000:,.0f}K → {mean(1, 'tokens') / 1000:,.0f}K ({pct(mean(1, 'tokens'), mean(0, 'tokens'))})"
            f" | mean change {seconds * 100:+.0f}% |"
        )

    full, ended = qwen_turn_limits()
    print(f"\nQwen turn-limit endings under prompt, skill and RAG: {ended}, already fully repaired: {full}")


if __name__ == "__main__":
    main()
