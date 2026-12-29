#!/usr/bin/env python3
"""Generate publication-quality figures for docs/research/final-evaluation/README.md.

Reads docs/research/final-evaluation/analysis_summary.json and writes 6 crisp 300-DPI
PNG figures under docs/research/final-evaluation/figures/.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "analysis_summary.json"
FIG_DIR = BASE_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

MODELS = ["gemma-4-e2b", "gemma-4-e4b", "qwen35-4b", "qwen35-9b"]
MODEL_LABELS = ["Gemma 4 E2B", "Gemma 4 E4B", "Qwen3.5 4B", "Qwen3.5 9B"]
CONDS = ["baseline", "prompt", "skill", "rag", "harness", "fine-tuning"]
COND_LABELS = ["Baseline", "Prompt", "Skill", "RAG", "Harness", "Fine-tuning"]

# Colorblind-safe Okabe-Ito-inspired palette
COND_COLORS = {
    "baseline": "#7F8C8D",
    "prompt": "#2E86AB",
    "skill": "#E69F00",
    "rag": "#009E73",
    "harness": "#6C5CE7",
    "fine-tuning": "#D55E00",
    "empty-rag": "#56B4E9",
}

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})


def fig1_heldout_macro(data: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 4.8), gridspec_kw={"width_ratios": [2.7, 1.15]})

    x = np.arange(len(MODELS))
    width = 0.13
    offsets = (np.arange(len(CONDS)) - (len(CONDS) - 1) / 2) * width

    for idx, c in enumerate(CONDS):
        means, err_lo, err_hi = [], [], []
        for m in MODELS:
            m_val, lo, hi = data["runs"][f"held-out/{m}/{c}"]["macro_ci"]
            means.append(m_val)
            err_lo.append(max(0.0, m_val - lo))
            err_hi.append(max(0.0, hi - m_val))
        bars = ax1.bar(
            x + offsets[idx],
            means,
            width * 0.92,
            label=COND_LABELS[idx],
            color=COND_COLORS[c],
            edgecolor="white",
            linewidth=0.6,
            yerr=[err_lo, err_hi],
            capsize=2.2,
            error_kw={"elinewidth": 0.9, "ecolor": "#2C3E50", "alpha": 0.75},
        )
        # Highlight model winner with a small star
        for mi, m in enumerate(MODELS):
            best_c = max(CONDS, key=lambda cc: data["runs"][f"held-out/{m}/{cc}"]["macro_ci"][0])
            if c == best_c:
                top = data["runs"][f"held-out/{m}/{c}"]["macro_ci"][2]
                ax1.text(x[mi] + offsets[idx], min(1.03, top + 0.015), "★", ha="center", va="bottom", fontsize=9, color="#111111")

    ax1.set_xticks(x)
    ax1.set_xticklabels(MODEL_LABELS, fontweight="bold")
    ax1.set_ylabel("Macro Repair Score (0–1)")
    ax1.set_ylim(0, 1.08)
    ax1.set_title("Official Held-out Macro Score by Model & Method (24×5 = 120 att/bar)")
    ax1.legend(ncol=3, loc="upper left", frameon=True, framealpha=0.92, fontsize=9)
    ax1.xaxis.grid(False)

    # Panel 2: 4-model mean horizontal bar sorted
    order = sorted(CONDS, key=lambda c: data["held_out_means"][c]["macro_ci"][0])
    y = np.arange(len(order))
    vals = [data["held_out_means"][c]["macro_ci"][0] for c in order]
    lo_e = [data["held_out_means"][c]["macro_ci"][0] - data["held_out_means"][c]["macro_ci"][1] for c in order]
    hi_e = [data["held_out_means"][c]["macro_ci"][2] - data["held_out_means"][c]["macro_ci"][0] for c in order]
    cols = [COND_COLORS[c] for c in order]
    lbls = [COND_LABELS[CONDS.index(c)] for c in order]

    ax2.barh(y, vals, color=cols, height=0.62, xerr=[lo_e, hi_e], capsize=3, error_kw={"elinewidth": 1.1, "ecolor": "#2C3E50"})
    for yi, (v, hi) in enumerate(zip(vals, hi_e)):
        ax2.text(v + hi + 0.012, yi, f"{v:.3f}", va="center", ha="left", fontsize=9.5, fontweight="bold")
    ax2.set_yticks(y)
    ax2.set_yticklabels(lbls, fontweight="bold")
    ax2.set_xlim(0.45, 0.92)
    ax2.set_xlabel("4-Model Mean Macro Score")
    ax2.set_title("4-Model Held-out Mean\n(95% Bootstrap CI)")
    ax2.yaxis.grid(False)

    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig1_heldout_macro_scores.png")
    plt.close(fig)


def fig2_paired_forest(data: dict) -> None:
    paired = {row["comparison"]: row for row in data["held_out_paired"]}
    vs_base = [
        "RAG − baseline",
        "Fine-tuning − baseline",
        "Harness − baseline",
        "Prompt − baseline",
        "Skill − baseline",
    ]
    incr = [
        "RAG − prompt",
        "Harness − skill",
        "Fine-tuning − prompt",
        "Skill − prompt",
        "Harness − RAG",
        "Skill − RAG",
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 4.7))
    model_markers = {"gemma-4-e2b": ("o", "#E69F00", "Gemma 4 E2B"),
                     "gemma-4-e4b": ("s", "#D55E00", "Gemma 4 E4B"),
                     "qwen35-4b": ("^", "#2E86AB", "Qwen3.5 4B"),
                     "qwen35-9b": ("D", "#6C5CE7", "Qwen3.5 9B")}

    def draw_panel(ax, comps, title, xlim):
        ys = np.arange(len(comps))[::-1]
        ax.axvline(0.0, color="#2C3E50", linewidth=1.2, linestyle="-", zorder=1)
        for yi, cname in zip(ys, comps):
            row = paired[cname]
            m_val, lo, hi = row["mean"]["macro_ci"]
            sig = (lo > 0) or (hi < 0)
            bar_color = "#009E73" if lo > 0 else ("#C0392B" if hi < 0 else "#7F8C8D")
            ax.errorbar(
                m_val, yi, xerr=[[m_val - lo], [hi - m_val]],
                fmt="o", color=bar_color, ecolor=bar_color, elinewidth=2.6, capsize=4, markersize=7.5, zorder=4
            )
            # Individual model point estimates slightly jittered vertically
            for j, m in enumerate(MODELS):
                mk, mc, _ = model_markers[m]
                pm_val = row["per_model"][m]["macro_ci"][0]
                ax.scatter(pm_val, yi - 0.24 + j * 0.08, marker=mk, color=mc, s=26, alpha=0.82, zorder=3)
            label_txt = f"{m_val:+.3f} [{lo:+.3f}, {hi:+.3f}]" + (" *" if sig else "")
            ax.text(xlim[1] - 0.005, yi + 0.14, label_txt, ha="right", va="bottom", fontsize=8.4,
                    fontweight="bold" if sig else "normal", color=bar_color if sig else "#34495E")
        ax.set_yticks(ys)
        ax.set_yticklabels(comps, fontweight="bold")
        ax.set_xlim(*xlim)
        ax.set_ylim(-0.6, len(comps) - 0.3)
        ax.set_xlabel("Paired Per-Scenario Macro Score Difference (Δ)")
        ax.set_title(title)
        ax.yaxis.grid(False)

    draw_panel(ax1, vs_base, "A. Total Gain vs Baseline (Held-out 24×5)", (-0.06, 0.26))
    draw_panel(ax2, incr, "B. Incremental Step Differences (Held-out 24×5)", (-0.16, 0.14))

    handles = [
        plt.Line2D([0], [0], marker=mk, color="w", markerfacecolor=mc, markersize=7, label=lbl)
        for mk, mc, lbl in model_markers.values()
    ] + [
        plt.Line2D([0], [0], marker="o", color="#009E73", linewidth=2.4, markersize=7, label="4-model mean (CI > 0)"),
        plt.Line2D([0], [0], marker="o", color="#C0392B", linewidth=2.4, markersize=7, label="4-model mean (CI < 0)"),
        plt.Line2D([0], [0], marker="o", color="#7F8C8D", linewidth=2.4, markersize=7, label="4-model mean (straddles 0)"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.09), frameon=True, fontsize=8.8)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig2_paired_deltas_forest.png")
    plt.close(fig)


def fig3_dev_vs_heldout(data: dict) -> None:
    ho_p = {row["comparison"]: row for row in data["held_out_paired"]}
    dv_p = {row["comparison"]: row for row in data["dev_paired"]}

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 4.7), gridspec_kw={"width_ratios": [1.35, 1.35]})

    # Panel A: 4-model mean gain over baseline (Dev vs Held-out)
    comps = ["Prompt − baseline", "RAG − baseline", "Skill − baseline", "Harness − baseline", "Fine-tuning − baseline"]
    short = ["Prompt", "RAG", "Skill", "Harness", "Fine-tuning"]
    x = np.arange(len(comps))
    w = 0.36
    dv_vals = [dv_p[c]["mean"]["macro_ci"][0] for c in comps]
    dv_lo = [dv_p[c]["mean"]["macro_ci"][0] - dv_p[c]["mean"]["macro_ci"][1] for c in comps]
    dv_hi = [dv_p[c]["mean"]["macro_ci"][2] - dv_p[c]["mean"]["macro_ci"][0] for c in comps]
    ho_vals = [ho_p[c]["mean"]["macro_ci"][0] for c in comps]
    ho_lo = [ho_p[c]["mean"]["macro_ci"][0] - ho_p[c]["mean"]["macro_ci"][1] for c in comps]
    ho_hi = [ho_p[c]["mean"]["macro_ci"][2] - ho_p[c]["mean"]["macro_ci"][0] for c in comps]

    ax1.bar(x - w/2, dv_vals, w, label="Development (46×1, tuned/trained)", color="#E69F00", alpha=0.88,
            yerr=[dv_lo, dv_hi], capsize=3, error_kw={"elinewidth": 1.0, "ecolor": "#2C3E50"})
    ax1.bar(x + w/2, ho_vals, w, label="Held-out (24×5, unseen official)", color="#009E73", alpha=0.92,
            yerr=[ho_lo, ho_hi], capsize=3, error_kw={"elinewidth": 1.0, "ecolor": "#2C3E50"})
    for i, (dv, hv) in enumerate(zip(dv_vals, ho_vals)):
        drop = hv - dv
        ax1.text(x[i] - w/2, dv + dv_hi[i] + 0.008, f"{dv:+.3f}", ha="center", va="bottom", fontsize=8.3, color="#9A6700", fontweight="bold")
        ax1.text(x[i] + w/2, hv + ho_hi[i] + 0.008, f"{hv:+.3f}", ha="center", va="bottom", fontsize=8.3, color="#006B4E", fontweight="bold")
        if abs(drop) >= 0.03:
            ax1.annotate(f"{drop:+.3f}", xy=(x[i] + w/2, hv), xytext=(x[i], max(dv, hv) + max(dv_hi[i], ho_hi[i]) + 0.032),
                         ha="center", fontsize=8.2, fontweight="bold", color="#C0392B")
    ax1.axhline(0, color="#2C3E50", linewidth=0.9)
    ax1.set_xticks(x)
    ax1.set_xticklabels(short, fontweight="bold")
    ax1.set_ylabel("4-Model Mean Δ vs Baseline")
    ax1.set_ylim(-0.02, 0.27)
    ax1.set_title("A. Dev-to-Held-out Generalization (4-Model Mean Δ vs Baseline)")
    ax1.legend(loc="upper left", frameon=True, fontsize=8.8)
    ax1.xaxis.grid(False)

    # Panel B: Per-model Fine-tuning - Prompt (Dev vs Held-out) vs RAG - Prompt (Held-out)
    xm = np.arange(len(MODELS))
    w2 = 0.26
    ft_dev = [dv_p["Fine-tuning − prompt"]["per_model"][m]["macro_ci"][0] for m in MODELS]
    ft_ho = [ho_p["Fine-tuning − prompt"]["per_model"][m]["macro_ci"][0] for m in MODELS]
    rag_ho = [ho_p["RAG − prompt"]["per_model"][m]["macro_ci"][0] for m in MODELS]

    ax2.bar(xm - w2, ft_dev, w2, label="Fine-tuning − Prompt (Dev, trained)", color="#D55E00", alpha=0.85)
    ax2.bar(xm, ft_ho, w2, label="Fine-tuning − Prompt (Held-out, unseen)", color="#E69F00", alpha=0.90)
    ax2.bar(xm + w2, rag_ho, w2, label="RAG − Prompt (Held-out, zero-training)", color="#009E73", alpha=0.92)
    for i in range(len(MODELS)):
        for off, val in [(-w2, ft_dev[i]), (0, ft_ho[i]), (w2, rag_ho[i])]:
            va = "bottom" if val >= 0 else "top"
            pad = 0.006 if val >= 0 else -0.006
            ax2.text(xm[i] + off, val + pad, f"{val:+.2f}", ha="center", va=va, fontsize=8.2, fontweight="bold")
    ax2.axhline(0, color="#2C3E50", linewidth=1.0)
    ax2.set_xticks(xm)
    ax2.set_xticklabels(MODEL_LABELS, fontweight="bold")
    ax2.set_ylabel("Incremental Δ over Prompt")
    ax2.set_ylim(-0.07, 0.23)
    ax2.set_title("B. Fine-Tuning Overfitting vs Zero-Training RAG (Δ over Prompt)")
    ax2.legend(loc="upper right", frameon=True, fontsize=8.4)
    ax2.xaxis.grid(False)

    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig3_dev_vs_heldout_generalization.png")
    plt.close(fig)


def fig4_efficiency_frontier(data: dict) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.2))
    for ax, m, mlabel in zip(axes.flat, MODELS, MODEL_LABELS):
        pts = []
        for c, clbl in zip(CONDS, COND_LABELS):
            r = data["runs"][f"held-out/{m}/{c}"]
            tok_k = r["mean_tokens"] / 1000.0
            score = r["macro_ci"][0]
            pts.append((tok_k, score, c, clbl))
            ax.scatter(tok_k, score, s=110, color=COND_COLORS[c], edgecolor="#111111", linewidth=0.9, zorder=4)
            # Offset labels smartly to avoid any dot/text collision
            dx, dy = 8, 6
            if m == "gemma-4-e2b":
                offsets_map = {
                    "baseline": (8, -6),
                    "prompt": (-44, 8),
                    "rag": (8, 8),
                    "skill": (8, -18),
                    "harness": (8, 6),
                    "fine-tuning": (-72, -10),
                }
                dx, dy = offsets_map[c]
            elif m == "gemma-4-e4b":
                offsets_map = {
                    "baseline": (8, -6),
                    "prompt": (8, -12),
                    "rag": (8, 4),
                    "skill": (8, -12),
                    "harness": (-10, 10),
                    "fine-tuning": (-74, -14),
                }
                dx, dy = offsets_map[c]
            elif m == "qwen35-4b":
                offsets_map = {
                    "baseline": (-14, 12),
                    "prompt": (6, -20),
                    "rag": (8, 6),
                    "skill": (8, 6),
                    "harness": (8, -16),
                    "fine-tuning": (-72, -8),
                }
                dx, dy = offsets_map[c]
            elif m == "qwen35-9b":
                offsets_map = {
                    "baseline": (8, -16),
                    "prompt": (8, 4),
                    "rag": (8, 6),
                    "skill": (8, 6),
                    "harness": (-58, -16),
                    "fine-tuning": (10, -2),
                }
                dx, dy = offsets_map[c]
            ax.annotate(f"{clbl}\n({score:.3f})", (tok_k, score), xytext=(dx, dy),
                        textcoords="offset points", fontsize=8.3, fontweight="bold", color=COND_COLORS[c])

        # Compute & plot Pareto frontier (higher score, lower tokens)
        pts_sorted = sorted(pts, key=lambda t: t[0])
        pareto = []
        best_s = -1.0
        for tok_k, score, c, clbl in pts_sorted:
            if score > best_s:
                pareto.append((tok_k, score))
                best_s = score
        if len(pareto) >= 2:
            ax.plot([p[0] for p in pareto], [p[1] for p in pareto], linestyle="--", color="#2C3E50", alpha=0.6, linewidth=1.3, zorder=2, label="Pareto frontier")

        ax.set_xscale("log")
        from matplotlib.ticker import ScalarFormatter, NullFormatter
        ax.xaxis.set_major_formatter(ScalarFormatter())
        ax.xaxis.set_minor_formatter(NullFormatter())
        if m in ("gemma-4-e2b", "gemma-4-e4b"):
            ax.set_xticks([15, 30, 60, 120, 250, 450])
        else:
            ax.set_xticks([200, 300, 400, 500, 600])
        ax.set_title(mlabel)
        ax.set_xlabel("Avg Processed Tokens per Attempt (K, log scale)")
        ax.set_ylabel("Held-out Macro Score")
        # Nice y limits per model
        ys = [p[1] for p in pts]
        ax.set_ylim(max(0.0, min(ys) - 0.06), min(1.02, max(ys) + 0.07))
        xs = [p[0] for p in pts]
        ax.set_xlim(min(xs) * 0.68, max(xs) * 1.42)
        ax.legend(loc="lower right", fontsize=8.2, frameon=True)

    fig.suptitle("RQ4 Efficiency Frontier: Held-out Macro Score vs Processed Tokens per Attempt", fontsize=13, fontweight="bold", y=1.01)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig4_efficiency_frontier.png")
    plt.close(fig)


def fig5_empty_rag_decomposition(data: dict) -> None:
    ed = data["empty_rag_decomposition"]
    keys = MODELS + ["mean"]
    labels = MODEL_LABELS + ["4-Model Mean"]

    fig, ax = plt.subplots(figsize=(10.5, 4.6))
    x = np.arange(len(keys))
    w = 0.25

    p_vals = [ed[k]["prompt"][0] for k in keys]
    e_vals = [ed[k]["empty_rag"][0] for k in keys]
    r_vals = [ed[k]["rag"][0] for k in keys]

    ax.bar(x - w, p_vals, w, label="Prompt (no search tool)", color=COND_COLORS["prompt"], edgecolor="white")
    ax.bar(x, e_vals, w, label="Empty-RAG (search prompt + empty index)", color=COND_COLORS["empty-rag"], edgecolor="white")
    ax.bar(x + w, r_vals, w, label="Full RAG (Kubernetes 1.37 docs)", color=COND_COLORS["rag"], edgecolor="white")

    for i, k in enumerate(keys):
        lift = r_vals[i] - e_vals[i]
        ax.text(x[i] - w, p_vals[i] + 0.012, f"{p_vals[i]:.3f}", ha="center", va="bottom", fontsize=8.2)
        ax.text(x[i], e_vals[i] + 0.012, f"{e_vals[i]:.3f}", ha="center", va="bottom", fontsize=8.2)
        ax.text(x[i] + w, r_vals[i] + 0.012, f"{r_vals[i]:.3f}", ha="center", va="bottom", fontsize=8.2, fontweight="bold", color="#006B4E")
        top = max(p_vals[i], e_vals[i], r_vals[i])
        ax.text(x[i] + 0.5 * w, top + 0.055, f"Retrieval:\n{lift:+.3f}", ha="center", va="bottom", fontsize=8.3,
                fontweight="bold", color="#007A59", bbox=dict(boxstyle="round,pad=0.22", facecolor="#E8F8F5", edgecolor="#009E73", lw=0.7))

    ax.axvline(3.5, color="#95A5A6", linestyle=":", linewidth=1.2)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontweight="bold")
    ax.set_ylabel("Development Macro Score (46×1)")
    ax.set_ylim(0, 1.12)
    ax.set_title("Empty-Index RAG Control: Separating Retrieval Lift from Search-Prompt Scaffolding (Dev 46×1)")
    ax.legend(loc="upper left", frameon=True, fontsize=9)
    ax.xaxis.grid(False)

    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig5_empty_rag_decomposition.png")
    plt.close(fig)


def fig6_consistency_and_terminations(data: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 4.7), gridspec_kw={"width_ratios": [1.25, 1.15]})

    # Panel A: RQ3 Repeatability across 96 model x scenario pairs per condition
    x = np.arange(len(CONDS))
    c5 = np.array([data["held_out_means"][c]["c_all"] for c in CONDS])
    cmid = np.array([data["held_out_means"][c]["c_some"] for c in CONDS])
    c0 = np.array([data["held_out_means"][c]["c_none"] for c in CONDS])

    ax1.bar(x, c5, label="5/5 attempts full repair (always solved)", color="#009E73", edgecolor="white")
    ax1.bar(x, cmid, bottom=c5, label="1–4/5 attempts full repair (inconsistent)", color="#E69F00", edgecolor="white")
    ax1.bar(x, c0, bottom=c5 + cmid, label="0/5 attempts full repair (never solved)", color="#CBD5E1", edgecolor="white")

    for i in range(len(CONDS)):
        ax1.text(x[i], c5[i] / 2, f"{c5[i]}", ha="center", va="center", color="white", fontweight="bold", fontsize=9.5)
        ax1.text(x[i], c5[i] + cmid[i] / 2, f"{cmid[i]}", ha="center", va="center", color="#111111", fontweight="bold", fontsize=9.5)
        ax1.text(x[i], c5[i] + cmid[i] + c0[i] / 2, f"{c0[i]}", ha="center", va="center", color="#334155", fontweight="bold", fontsize=9.5)

    ax1.set_xticks(x)
    ax1.set_xticklabels(COND_LABELS, fontweight="bold")
    ax1.set_ylabel("Model × Scenario Pairs (out of 96)")
    ax1.set_ylim(0, 122)
    ax1.set_title("A. RQ3 Repeatability Across 5 Held-out Attempts (96 Pairs/Method)")
    ax1.legend(loc="upper center", ncol=1, frameon=True, fontsize=8.5)
    ax1.xaxis.grid(False)

    # Panel B: 50-Turn Limit Hit Rate (%) — Prompt vs Fine-Tuning across 4 models
    xm = np.arange(len(MODELS))
    w = 0.34
    tl_prompt = [data["runs"][f"held-out/{m}/prompt"]["terminations"].get("turn_limit", 0) / 120 * 100 for m in MODELS]
    tl_ft = [data["runs"][f"held-out/{m}/fine-tuning"]["terminations"].get("turn_limit", 0) / 120 * 100 for m in MODELS]

    ax2.bar(xm - w/2, tl_prompt, w, label="Prompt (base model)", color=COND_COLORS["prompt"], edgecolor="white")
    ax2.bar(xm + w/2, tl_ft, w, label="Fine-tuning (Qwen 9B teacher LoRA)", color=COND_COLORS["fine-tuning"], edgecolor="white")
    for i in range(len(MODELS)):
        ax2.text(xm[i] - w/2, tl_prompt[i] + 1.5, f"{tl_prompt[i]:.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#2E86AB")
        ax2.text(xm[i] + w/2, tl_ft[i] + 1.5, f"{tl_ft[i]:.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#B84A00")

    ax2.set_xticks(xm)
    ax2.set_xticklabels(MODEL_LABELS, fontweight="bold")
    ax2.set_ylabel("Attempts Hitting 50-Turn Limit (%)")
    ax2.set_ylim(0, 72)
    ax2.set_title("B. Cross-Family vs Same-Family LoRA Turn-Limit Rate (Held-out)")
    ax2.legend(loc="upper right", frameon=True, fontsize=8.8)
    ax2.xaxis.grid(False)

    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig6_rq2_rq3_consistency_and_terminations.png")
    plt.close(fig)


def main() -> None:
    data = json.loads(DATA_PATH.read_text())
    fig1_heldout_macro(data)
    fig2_paired_forest(data)
    fig3_dev_vs_heldout(data)
    fig4_efficiency_frontier(data)
    fig5_empty_rag_decomposition(data)
    fig6_consistency_and_terminations(data)
    print("Generated 6 figures in", FIG_DIR)
    for p in sorted(FIG_DIR.glob("*.png")):
        print(f"  {p.name} ({p.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
