#!/usr/bin/env python3
"""Generate publication figures for the held-out post-hoc diagnostic controls study."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

STUDY_DIR = Path(__file__).resolve().parent
SUMMARY = json.loads((STUDY_DIR / "analysis_summary.json").read_text())
FIG_DIR = STUDY_DIR / "figures"
FIG_DIR.mkdir(exist_ok=True)

MODELS = ["gemma-4-e2b", "gemma-4-e4b", "qwen35-4b", "qwen35-9b"]
LABELS = ["Gemma 4\nE2B", "Gemma 4\nE4B", "Qwen3.5\n4B", "Qwen3.5\n9B", "4-Model\nMean"]

plt.rcParams.update(
    {
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 9.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linestyle": "--",
        "figure.dpi": 200,
    }
)


def _err(ci: list[float]) -> tuple[float, float]:
    return max(0.0, ci[0] - ci[1]), max(0.0, ci[2] - ci[0])


def fig1_empty_rag() -> None:
    ca = SUMMARY["control_a_empty_rag"]
    series = [
        ("Prompt (no search)", "prompt", "#64748b"),
        ("Empty-RAG (empty index)", "empty_rag", "#f59e0b"),
        ("Full RAG (K8s 1.37 docs)", "rag", "#2563eb"),
    ]
    x = np.arange(len(LABELS))
    w = 0.25
    fig, ax = plt.subplots(figsize=(9.8, 4.9))

    for idx, (label, key, color) in enumerate(series):
        cis = [ca["per_model"][m][key] for m in MODELS] + [ca["four_model_mean"][key]]
        ys = [c[0] for c in cis]
        lo = [_err(c)[0] for c in cis]
        hi = [_err(c)[1] for c in cis]
        bars = ax.bar(
            x + (idx - 1) * w,
            ys,
            w,
            yerr=[lo, hi],
            capsize=3,
            color=color,
            alpha=0.9,
            label=label,
            error_kw={"elinewidth": 1.1, "ecolor": "#1e293b"},
        )
        for b, c in zip(bars, cis):
            ax.text(b.get_x() + b.get_width() / 2, c[2] + 0.012, f"{c[0]:.3f}", ha="center", va="bottom", fontsize=7.4)

    # Annotate retrieval lift (RAG - Empty) above each group
    lifts = [ca["per_model"][m]["rag_minus_empty"] for m in MODELS] + [ca["four_model_mean"]["rag_minus_empty"]]
    for i, lift in enumerate(lifts):
        top = max(
            (ca["per_model"][MODELS[i]][k][2] if i < 4 else ca["four_model_mean"][k][2])
            for _, k, _ in series
        )
        sig = " *" if lift[1] > 0 or lift[2] < 0 else ""
        col = "#15803d" if lift[1] > 0 else ("#b91c1c" if lift[2] < 0 else "#334155")
        ax.text(
            x[i],
            top + 0.068,
            f"RAG−Empty\n{lift[0]:+.3f}{sig}",
            ha="center",
            va="bottom",
            fontsize=7.8,
            fontweight="bold" if sig else "normal",
            color=col,
        )

    ax.axvline(3.5, color="#94a3b8", linestyle=":", linewidth=1.1)
    ax.set_xticks(x)
    ax.set_xticklabels(LABELS)
    ax.set_ylim(0.0, 1.18)
    ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel("Held-out macro repair score (24 × 5)")
    ax.set_title("Control A: Held-Out Empty-Index RAG Decomposition (* 95% paired CI excludes 0)", pad=28)
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig1_empty_rag_heldout.png", bbox_inches="tight")
    plt.close(fig)


def fig2_rag_check() -> None:
    cb = SUMMARY["control_b_rag_check"]
    series = [
        ("Prompt", "prompt", "#64748b"),
        ("Skill", "skill", "#a855f7"),
        ("Harness (RAG+skills+check)", "harness", "#f97316"),
        ("RAG", "rag", "#2563eb"),
        ("RAG+check (skill-free Harness)", "rag_check", "#16a34a"),
    ]
    x = np.arange(len(LABELS))
    w = 0.16
    fig, ax = plt.subplots(figsize=(10.5, 5.1))

    for idx, (label, key, color) in enumerate(series):
        cis = [cb["per_model"][m][key] for m in MODELS] + [cb["four_model_mean"][key]]
        ys = [c[0] for c in cis]
        lo = [_err(c)[0] for c in cis]
        hi = [_err(c)[1] for c in cis]
        ax.bar(
            x + (idx - 2) * w,
            ys,
            w,
            yerr=[lo, hi],
            capsize=2.5,
            color=color,
            alpha=0.92,
            label=label,
            error_kw={"elinewidth": 1.0, "ecolor": "#1e293b"},
        )

    deltas = [cb["per_model"][m]["rag_check_minus_harness"] for m in MODELS] + [
        cb["four_model_mean"]["rag_check_minus_harness"]
    ]
    for i, d in enumerate(deltas):
        top = max(
            (cb["per_model"][MODELS[i]][k][2] if i < 4 else cb["four_model_mean"][k][2])
            for _, k, _ in series
        )
        sig = " *" if d[1] > 0 or d[2] < 0 else ""
        col = "#15803d" if d[1] > 0 else "#475569"
        ax.text(
            x[i],
            top + 0.035,
            f"Drop skills\n{d[0]:+.3f}{sig}",
            ha="center",
            va="bottom",
            fontsize=7.8,
            fontweight="bold" if sig else "normal",
            color=col,
        )

    ax.axvline(3.5, color="#94a3b8", linestyle=":", linewidth=1.1)
    ax.set_xticks(x)
    ax.set_xticklabels(LABELS)
    ax.set_ylim(0.0, 1.16)
    ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel("Held-out macro repair score (24 × 5)")
    ax.set_title("Control B: Skill-Free Harness (RAG+check) vs Main Conditions (* 95% paired CI excludes 0)", pad=38)
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=3, fontsize=8.5)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig2_rag_check_ablation.png", bbox_inches="tight")
    plt.close(fig)


def fig3_turn_cap_100() -> None:
    cc = SUMMARY["control_c_turn_cap_100"]
    anchors = SUMMARY["anchors"]
    runs = SUMMARY["runs"]["turn-cap-100"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.4))

    # Panel A: 50-turn vs 100-turn macro & best 50-turn comparison
    groups = [
        ("Gemma 4 E2B\n(LoRA Fine-tuned)", anchors["gemma-4-e2b"]["prompt"], anchors["gemma-4-e2b"]["rag"], anchors["gemma-4-e2b"]["fine-tuning"], runs["gemma-4-e2b-ft"], cc["gemma-4-e2b-ft"]["delta_100_minus_50"]),
        ("Qwen3.5 4B\n(Prompt)", anchors["qwen35-4b"]["baseline"], anchors["qwen35-4b"]["rag"], anchors["qwen35-4b"]["prompt"], runs["qwen35-4b-prompt"], cc["qwen35-4b-prompt"]["delta_100_minus_50"]),
    ]
    x = np.arange(len(groups))
    w = 0.24
    for i, (title, ref1, rag, r50, r100, delta) in enumerate(groups):
        c_rag, c_50, c_100 = rag["macro_ci"], r50["macro_ci"], r100["macro_ci"]
        for off, ci, col, lab in [
            (-w, c_rag, "#2563eb", "50-turn RAG (ref)" if i == 0 else None),
            (0.0, c_50, "#f59e0b", "50-turn same cond." if i == 0 else None),
            (w, c_100, "#16a34a", "100-turn same cond." if i == 0 else None),
        ]:
            ax1.bar(i + off, ci[0], w, yerr=[[_err(ci)[0]], [_err(ci)[1]]], capsize=3, color=col, alpha=0.92, label=lab, error_kw={"elinewidth": 1.1, "ecolor": "#1e293b"})
            ax1.text(i + off, ci[2] + 0.012, f"{ci[0]:.3f}", ha="center", va="bottom", fontsize=7.8)
        sig = " *" if delta[1] > 0 else ""
        ax1.text(i, max(c_100[2], c_rag[2]) + 0.068, f"100t − 50t: {delta[0]:+.3f}{sig}", ha="center", fontsize=8.5, fontweight="bold", color="#15803d")

    ax1.set_xticks(x)
    ax1.set_xticklabels([g[0] for g in groups])
    ax1.set_ylim(0.0, 1.14)
    ax1.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax1.set_ylabel("Held-out macro repair score")
    ax1.set_title("A. Macro score: 50-turn vs 100-turn cap")
    ax1.legend(frameon=False, loc="upper left", fontsize=8.2)

    # Panel B: Stacked attempt outcomes (120 attempts each)
    bars_data = [
        ("E2B-FT\n50t", anchors["gemma-4-e2b"]["fine-tuning"]),
        ("E2B-FT\n100t", runs["gemma-4-e2b-ft"]),
        ("Qwen 4B\n50t", anchors["qwen35-4b"]["prompt"]),
        ("Qwen 4B\n100t", runs["qwen35-4b-prompt"]),
    ]
    cats = [
        ("Solved ≤50 turns", "#16a34a"),
        ("Solved 51–100 turns", "#86efac"),
        ("Early stop (unsolved)", "#94a3b8"),
        ("Turn-limit (unsolved)", "#f97316"),
        ("1,800s timeout", "#dc2626"),
    ]
    bx = np.arange(len(bars_data))
    bottom = np.zeros(len(bars_data))
    for cname, col in cats:
        vals = []
        for _, r in bars_data:
            t = r["terminations"]
            tot_solved = r["n_full"]
            gt50 = r.get("solved_gt50_turns", 0)
            if cname == "Solved ≤50 turns":
                vals.append(tot_solved - gt50)
            elif cname == "Solved 51–100 turns":
                vals.append(gt50)
            elif cname == "Early stop (unsolved)":
                vals.append(t.get("early_stop_unsolved", 0))
            elif cname == "Turn-limit (unsolved)":
                vals.append(t.get("turn_limit_unsolved", 0))
            else:
                vals.append(t.get("timeout_1800s", 0))
        arr = np.asarray(vals, dtype=float)
        ax2.bar(bx, arr, 0.55, bottom=bottom, color=col, label=cname, alpha=0.92)
        for j, v in enumerate(arr):
            if v >= 6:
                ax2.text(bx[j], bottom[j] + v / 2, f"{int(v)}", ha="center", va="center", fontsize=8, fontweight="bold", color="#0f172a")
        bottom += arr

    ax2.set_xticks(bx)
    ax2.set_xticklabels([b[0] for b in bars_data])
    ax2.set_ylim(0, 145)
    ax2.set_ylabel("Attempts (out of 120)")
    ax2.set_title("B. Attempt outcome & >50-turn rescues")
    ax2.legend(frameon=False, loc="upper center", ncol=2, fontsize=7.8)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig3_turn_cap_100.png", bbox_inches="tight")
    plt.close(fig)


def fig4_forest() -> None:
    ca = SUMMARY["control_a_empty_rag"]
    cb = SUMMARY["control_b_rag_check"]
    cc = SUMMARY["control_c_turn_cap_100"]

    rows = [
        ("Control A · Empty-RAG − Prompt (4-model mean)", ca["four_model_mean"]["empty_minus_prompt"]),
        ("Control A · RAG − Empty-RAG (4-model mean)", ca["four_model_mean"]["rag_minus_empty"]),
        ("Control A · RAG − Empty-RAG (Gemma 4 E2B)", ca["per_model"]["gemma-4-e2b"]["rag_minus_empty"]),
        ("Control B · RAG+check − RAG (4-model mean)", cb["four_model_mean"]["rag_check_minus_rag"]),
        ("Control B · RAG+check − Harness (4-model mean)", cb["four_model_mean"]["rag_check_minus_harness"]),
        ("Control B · RAG+check − Prompt (4-model mean)", cb["four_model_mean"]["rag_check_minus_prompt"]),
        ("Control C · 100t − 50t Macro (Gemma 4 E2B FT)", cc["gemma-4-e2b-ft"]["delta_100_minus_50"]),
        ("Control C · 100t − 50t Full-Rate (Gemma 4 E2B FT)", cc["gemma-4-e2b-ft"]["full_delta_100_minus_50"]),
        ("Control C · 100t − 50t Macro (Qwen3.5 4B Prompt)", cc["qwen35-4b-prompt"]["delta_100_minus_50"]),
        ("Control C · 100t − 50t Full-Rate (Qwen3.5 4B Prompt)", cc["qwen35-4b-prompt"]["full_delta_100_minus_50"]),
    ]

    fig, ax = plt.subplots(figsize=(9.5, 5.0))
    y = np.arange(len(rows))[::-1]
    ax.axvline(0.0, color="#0f172a", linestyle="--", linewidth=1.0)

    for yi, (label, ci) in zip(y, rows):
        sig = ci[1] > 0 or ci[2] < 0
        col = "#16a34a" if ci[1] > 0 else ("#dc2626" if ci[2] < 0 else "#64748b")
        ax.errorbar(
            ci[0],
            yi,
            xerr=[[_err(ci)[0]], [_err(ci)[1]]],
            fmt="o",
            color=col,
            ecolor=col,
            elinewidth=2.0,
            capsize=4,
            markersize=6.5,
        )
        ax.text(
            ci[2] + 0.008,
            yi,
            f"{ci[0]:+.3f} [{ci[1]:+.3f}, {ci[2]:+.3f}]",
            va="center",
            ha="left",
            fontsize=8.2,
            fontweight="bold" if sig else "normal",
            color=col,
        )

    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows], fontsize=8.8)
    ax.set_xlim(-0.10, 0.36)
    ax.set_xlabel("Paired per-scenario difference (95% bootstrap CI, S = 24)")
    ax.set_title("Summary of Key Paired Diagnostic Contrasts (Green = 95% CI > 0)")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig4_paired_diagnostic_deltas.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    fig1_empty_rag()
    fig2_rag_check()
    fig3_turn_cap_100()
    fig4_forest()
    print("Generated 4 figures in", FIG_DIR)
