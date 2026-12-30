#!/usr/bin/env python3
"""Generate publication figures for the held-out quantization sweep study."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

QUANT_DIR = Path(__file__).resolve().parent
SUMMARY_PATH = QUANT_DIR / "analysis_summary.json"
FIG_DIR = QUANT_DIR / "figures"

FAMILY_COLORS = {
    "gemma-4-e2b": "#1f77b4",
    "gemma-4-e4b": "#ff7f0e",
    "qwen35-4b": "#2ca02c",
    "qwen35-9b": "#d62728",
}

FAMILY_LABELS = {
    "gemma-4-e2b": "Gemma 4 E2B",
    "gemma-4-e4b": "Gemma 4 E4B",
    "qwen35-4b": "Qwen3.5 4B",
    "qwen35-9b": "Qwen3.5 9B",
}


def setup_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 11,
            "axes.labelsize": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "grid.linestyle": "--",
            "figure.dpi": 200,
        }
    )


def fig1_degradation(data: dict) -> None:
    runs = data["runs"]
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8), sharey=False)

    # Panel A: Macro score vs nominal bit width
    ax = axes[0]
    series_defs = [
        ("gemma-4-e2b", ["gemma-4-e2b-qat-q2", "gemma-4-e2b", "gemma-4-e2b-q8"], "o", "-", "Gemma 4 E2B (QAT Q2/Q4, Q8)"),
        ("gemma-4-e4b", ["gemma-4-e4b-qat-q2", "gemma-4-e4b", "gemma-4-e4b-q8"], "s", "-", "Gemma 4 E4B (QAT Q2/Q4, Q8)"),
        ("gemma-4-e4b", ["gemma-4-e4b-ptq-q2", "gemma-4-e4b-ptq-q4", "gemma-4-e4b-q8"], "s", "--", "Gemma 4 E4B (PTQ Q2/Q4, Q8)"),
        ("qwen35-4b",   ["qwen35-4b-q2", "qwen35-4b", "qwen35-4b-q8"], "^", "-", "Qwen3.5 4B (PTQ)"),
        ("qwen35-9b",   ["qwen35-9b-q2", "qwen35-9b-q3", "qwen35-9b", "qwen35-9b-q8"], "D", "-", "Qwen3.5 9B (PTQ)"),
    ]
    offsets = {"gemma-4-e2b": -0.10, "gemma-4-e4b": -0.03, "qwen35-4b": 0.04, "qwen35-9b": 0.11}

    for idx, (fam, ids, marker, ls, label) in enumerate(series_defs):
        present = [i for i in ids if i in runs]
        xs = [runs[i]["bits"] + offsets[fam] + (0.04 if ls == "--" else 0.0) for i in present]
        ys = [runs[i]["macro_ci"][0] for i in present]
        lo = [runs[i]["macro_ci"][0] - runs[i]["macro_ci"][1] for i in present]
        hi = [runs[i]["macro_ci"][2] - runs[i]["macro_ci"][0] for i in present]
        mfc = "white" if ls == "--" else FAMILY_COLORS[fam]
        ax.errorbar(
            xs, ys, yerr=[lo, hi], marker=marker, linestyle=ls, color=FAMILY_COLORS[fam],
            markerfacecolor=mfc, markeredgewidth=1.4, linewidth=1.8, markersize=6.5,
            capsize=3, label=label, alpha=0.92,
        )

    ax.set_xticks([2, 3, 4, 8])
    ax.set_xticklabels(["2-bit\n(Q2_K_XL)", "3-bit\n(Q3_K_M)", "4-bit\n(Q4_K)", "8-bit\n(Q8_0)"])
    ax.set_ylim(0.05, 1.03)
    ax.set_ylabel("Held-out macro score (95% CI)")
    ax.set_title("A. Repair accuracy across quantization bit-widths")
    ax.legend(loc="lower right", fontsize=8.2, frameon=True, framealpha=0.92)

    # Panel B: Full-repair rate (%)
    ax = axes[1]
    for fam, ids, marker, ls, label in series_defs:
        present = [i for i in ids if i in runs]
        xs = [runs[i]["bits"] + offsets[fam] + (0.04 if ls == "--" else 0.0) for i in present]
        ys = [runs[i]["full_ci"][0] * 100.0 for i in present]
        lo = [(runs[i]["full_ci"][0] - runs[i]["full_ci"][1]) * 100.0 for i in present]
        hi = [(runs[i]["full_ci"][2] - runs[i]["full_ci"][0]) * 100.0 for i in present]
        mfc = "white" if ls == "--" else FAMILY_COLORS[fam]
        ax.errorbar(
            xs, ys, yerr=[lo, hi], marker=marker, linestyle=ls, color=FAMILY_COLORS[fam],
            markerfacecolor=mfc, markeredgewidth=1.4, linewidth=1.8, markersize=6.5,
            capsize=3, alpha=0.92,
        )

    ax.set_xticks([2, 3, 4, 8])
    ax.set_xticklabels(["2-bit\n(Q2_K_XL)", "3-bit\n(Q3_K_M)", "4-bit\n(Q4_K)", "8-bit\n(Q8_0)"])
    ax.set_ylim(-3, 102)
    ax.set_ylabel("Full-repair rate (%) (95% CI)")
    ax.set_title("B. Full-repair rate (score = 1.0) across bit-widths")

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig1_quantization_degradation.png", bbox_inches="tight")
    plt.close(fig)


def fig2_iso_vram_frontier(data: dict) -> None:
    runs = data["runs"]
    fig, ax = plt.subplots(figsize=(9.5, 5.4))

    # Connect within-family curves
    curves = [
        ("gemma-4-e2b", ["gemma-4-e2b-qat-q2", "gemma-4-e2b", "gemma-4-e2b-q8"], "-"),
        ("gemma-4-e4b", ["gemma-4-e4b-qat-q2", "gemma-4-e4b", "gemma-4-e4b-q8"], "-"),
        ("gemma-4-e4b", ["gemma-4-e4b-ptq-q2", "gemma-4-e4b-ptq-q4", "gemma-4-e4b-q8"], ":"),
        ("qwen35-4b",   ["qwen35-4b-q2", "qwen35-4b", "qwen35-4b-q8"], "-"),
        ("qwen35-9b",   ["qwen35-9b-q2", "qwen35-9b-q3", "qwen35-9b", "qwen35-9b-q8"], "-"),
    ]
    for fam, ids, ls in curves:
        pts = [(runs[i]["gguf"]["size_gib"], runs[i]["macro_ci"][0]) for i in ids if i in runs]
        if len(pts) >= 2:
            ax.plot([p[0] for p in pts], [p[1] for p in pts], linestyle=ls, color=FAMILY_COLORS[fam], alpha=0.55, linewidth=1.6)

    # Compute Pareto-dominant frontier (maximize score, minimize GiB)
    all_pts = sorted(
        [(runs[k]["gguf"]["size_gib"], runs[k]["macro_ci"][0], k) for k in runs],
        key=lambda x: (x[0], -x[1]),
    )
    pareto = []
    best_y = -1.0
    for x, y, k in all_pts:
        if y > best_y + 1e-6:
            pareto.append((x, y, k))
            best_y = y
    if len(pareto) >= 2:
        ax.plot(
            [p[0] for p in pareto], [p[1] for p in pareto],
            color="#222222", linestyle="--", linewidth=2.0, alpha=0.7,
            label="Pareto-optimal frontier", zorder=2,
        )

    # Plot points + clean non-overlapping labels
    label_offsets = {
        "gemma-4-e2b-qat-q2": (-16, -18),
        "gemma-4-e2b":        (8, -14),
        "gemma-4-e2b-q8":     (8, -4),
        "gemma-4-e4b-qat-q2": (8, -16),
        "gemma-4-e4b-ptq-q2": (9, -4),
        "gemma-4-e4b":        (-102, 2),
        "gemma-4-e4b-ptq-q4": (9, -6),
        "gemma-4-e4b-q8":     (-24, -18),
        "qwen35-4b-q2":       (9, 4),
        "qwen35-4b":          (-24, 11),
        "qwen35-4b-q8":       (-96, 4),
        "qwen35-9b-q2":       (9, 4),
        "qwen35-9b-q3":       (-102, 8),
        "qwen35-9b":          (-28, 10),
        "qwen35-9b-q8":       (-58, -18),
    }
    short_names = {
        "gemma-4-e2b-qat-q2": "E2B QAT-Q2",
        "gemma-4-e2b":        "E2B QAT-Q4",
        "gemma-4-e2b-q8":     "E2B Q8",
        "gemma-4-e4b-qat-q2": "E4B QAT-Q2",
        "gemma-4-e4b-ptq-q2": "E4B PTQ-Q2",
        "gemma-4-e4b":        "E4B QAT-Q4",
        "gemma-4-e4b-ptq-q4": "E4B PTQ-Q4",
        "gemma-4-e4b-q8":     "E4B Q8",
        "qwen35-4b-q2":       "Qwen 4B Q2",
        "qwen35-4b":          "Qwen 4B Q4",
        "qwen35-4b-q8":       "Qwen 4B Q8",
        "qwen35-9b-q2":       "Qwen 9B Q2",
        "qwen35-9b-q3":       "Qwen 9B Q3",
        "qwen35-9b":          "Qwen 9B Q4",
        "qwen35-9b-q8":       "Qwen 9B Q8",
    }
    plotted_fams = set()
    for pid, r in runs.items():
        fam = r["family"]
        x = r["gguf"]["size_gib"]
        y = r["macro_ci"][0]
        is_ptq_alt = pid in ("gemma-4-e4b-ptq-q2", "gemma-4-e4b-ptq-q4")
        lbl = FAMILY_LABELS[fam] if (fam not in plotted_fams and not is_ptq_alt) else None
        if lbl:
            plotted_fams.add(fam)
        ax.scatter(
            [x], [y], s=78, color=FAMILY_COLORS[fam],
            facecolors="white" if is_ptq_alt else FAMILY_COLORS[fam],
            edgecolors=FAMILY_COLORS[fam], linewidths=1.8, zorder=4, label=lbl,
        )
        dx, dy = label_offsets.get(pid, (6, 4))
        ax.annotate(
            f"{short_names[pid]} ({y:.3f})",
            xy=(x, y), xytext=(dx, dy), textcoords="offset points",
            fontsize=8.2, color="#222222",
        )

    ax.set_xlabel("GGUF model file size (GiB)")
    ax.set_ylabel("Held-out macro score")
    ax.set_xlim(1.5, 10.2)
    ax.set_ylim(0.12, 1.01)
    ax.set_title("Accuracy–memory Pareto frontier across 15 quantized checkpoints (prompt agent)")
    ax.legend(loc="lower right", fontsize=8.8, frameon=True, framealpha=0.94)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig2_iso_vram_frontier.png", bbox_inches="tight")
    plt.close(fig)


def fig3_throughput_and_mtp(data: dict) -> None:
    runs = data["runs"]
    sweep = (data.get("controlled_speed_sweep") or {}).get("results") or {}
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.1))

    primary_series = [
        ("gemma-4-e2b", ["gemma-4-e2b-qat-q2", "gemma-4-e2b", "gemma-4-e2b-q8"], "o", "Gemma 4 E2B (QAT Q2/Q4, Q8)"),
        ("gemma-4-e4b", ["gemma-4-e4b-qat-q2", "gemma-4-e4b", "gemma-4-e4b-q8"], "s", "Gemma 4 E4B (QAT Q2/Q4, Q8)"),
        ("qwen35-4b",   ["qwen35-4b-q2", "qwen35-4b", "qwen35-4b-q8"], "^", "Qwen3.5 4B (PTQ)"),
        ("qwen35-9b",   ["qwen35-9b-q2", "qwen35-9b-q3", "qwen35-9b", "qwen35-9b-q8"], "D", "Qwen3.5 9B (PTQ)"),
    ]

    # Panel A: Controlled 1-slot RTX 3090 decode throughput (solid = MTP on, dotted = MTP off)
    ax = axes[0]
    for fam, ids, marker, label in primary_series:
        present = [i for i in ids if i in sweep]
        xs = [runs[i]["bits"] for i in present]
        ys_on = [sweep[i]["on_tg"] for i in present]
        ys_off = [sweep[i]["off_tg"] for i in present]
        ax.plot(
            xs, ys_on, marker=marker, linestyle="-", color=FAMILY_COLORS[fam],
            linewidth=2.0, markersize=6.8, label=label,
        )
        ax.plot(
            xs, ys_off, marker=marker, linestyle=":", color=FAMILY_COLORS[fam],
            markerfacecolor="white", markeredgewidth=1.2, linewidth=1.3, markersize=5.2, alpha=0.72,
        )
    # Also show E4B PTQ-Q2 / PTQ-Q4 MTP-on points as hollow squares
    ptq_ids = ["gemma-4-e4b-ptq-q2", "gemma-4-e4b-ptq-q4", "gemma-4-e4b-q8"]
    if all(i in sweep for i in ptq_ids):
        ax.plot(
            [runs[i]["bits"] for i in ptq_ids],
            [sweep[i]["on_tg"] for i in ptq_ids],
            marker="s", linestyle="--", color=FAMILY_COLORS["gemma-4-e4b"],
            markerfacecolor="white", markeredgewidth=1.4, linewidth=1.4, markersize=6.0,
            label="Gemma 4 E4B (PTQ Q2/Q4, MTP on)",
        )
    # Dummy legend entry explaining dotted = MTP off
    ax.plot([], [], linestyle=":", color="#444444", linewidth=1.4, label="Dotted = MTP off (same family color)")

    # Callout for b10964 TQ2_0 CPU fallback
    ax.scatter([2.0], [3.1], marker="x", s=70, color="#666666", linewidths=2.0, zorder=5)
    ax.annotate(
        "b10964 TQ2_0 CPU fallback\n(3.1 t/s; fixed in b13741)",
        xy=(2.0, 3.1), xytext=(2.7, 28),
        arrowprops={"arrowstyle": "->", "color": "#555555", "lw": 1.1},
        fontsize=8.1, color="#444444",
    )
    ax.set_xticks([2, 3, 4, 8])
    ax.set_xticklabels(["2-bit", "3-bit", "4-bit", "8-bit"])
    ax.set_ylim(-10, 505)
    ax.set_ylabel("Single-slot decode throughput (tok/s)")
    ax.set_title("A. Controlled 1-slot decode on RTX 3090 (b13741, MTP on vs off)")
    ax.legend(loc="upper right", fontsize=7.6, frameon=True, framealpha=0.96, ncol=1)

    # Panel B: Live held-out benchmark MTP draft acceptance (%) — concurrency-invariant
    ax = axes[1]
    series_b = [
        ("gemma-4-e2b", ["gemma-4-e2b-qat-q2", "gemma-4-e2b", "gemma-4-e2b-q8"], "o", "-", "Gemma 4 E2B"),
        ("gemma-4-e4b", ["gemma-4-e4b-qat-q2", "gemma-4-e4b", "gemma-4-e4b-q8"], "s", "-", "Gemma 4 E4B (QAT Q2/Q4)"),
        ("gemma-4-e4b", ["gemma-4-e4b-ptq-q2", "gemma-4-e4b-ptq-q4", "gemma-4-e4b-q8"], "s", "--", "Gemma 4 E4B (PTQ Q2/Q4)"),
        ("qwen35-4b",   ["qwen35-4b-q2", "qwen35-4b", "qwen35-4b-q8"], "^", "-", "Qwen3.5 4B"),
        ("qwen35-9b",   ["qwen35-9b-q2", "qwen35-9b-q3", "qwen35-9b", "qwen35-9b-q8"], "D", "-", "Qwen3.5 9B"),
    ]
    for fam, ids, marker, ls, label in series_b:
        present = [i for i in ids if i in runs]
        xs = [runs[i]["bits"] for i in present]
        ys = [runs[i]["tokens"]["mtp_acc_pct"] for i in present]
        mfc = "white" if ls == "--" else FAMILY_COLORS[fam]
        ax.plot(
            xs, ys, marker=marker, linestyle=ls, color=FAMILY_COLORS[fam],
            markerfacecolor=mfc, markeredgewidth=1.4, linewidth=1.9, markersize=6.8,
            label=label,
        )
    ax.set_xticks([2, 3, 4, 8])
    ax.set_xticklabels(["2-bit", "3-bit", "4-bit", "8-bit"])
    ax.set_ylim(20, 76)
    ax.set_ylabel("Held-out benchmark MTP draft acceptance (%)")
    ax.set_title("B. Speculative MTP acceptance in held-out runs (concurrency-invariant)")
    ax.annotate(
        "External Q8_0 drafter\ndiverges at 2-bit (−15 pp)",
        xy=(2.0, runs["gemma-4-e2b-qat-q2"]["tokens"]["mtp_acc_pct"]),
        xytext=(3.5, 23.5),
        arrowprops={"arrowstyle": "->", "color": FAMILY_COLORS["gemma-4-e2b"], "lw": 1.1},
        fontsize=8.2, color="#333333",
    )

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig3_throughput_and_mtp.png", bbox_inches="tight")
    plt.close(fig)


def fig4_paired_deltas(data: dict) -> None:
    wf = data["within_family"]
    qv = data["qat_vs_ptq"]
    iso = data["iso_vram"]

    rows: list[tuple[str, list[float], str]] = []

    # Group 1: Q4 vs Q8_0 (4-bit retention)
    for fam, q4_id, lbl in [
        ("gemma-4-e2b", "gemma-4-e2b", "Gemma 4 E2B: Q4 − Q8"),
        ("gemma-4-e4b", "gemma-4-e4b", "Gemma 4 E4B: QAT-Q4 − Q8"),
        ("gemma-4-e4b", "gemma-4-e4b-ptq-q4", "Gemma 4 E4B: PTQ-Q4 − Q8"),
        ("qwen35-4b",   "qwen35-4b",   "Qwen3.5 4B: Q4 − Q8"),
        ("qwen35-9b",   "qwen35-9b",   "Qwen3.5 9B: Q4 − Q8"),
    ]:
        ci = (wf.get(fam, {}).get(q4_id) or {}).get("minus_q8_macro")
        if ci:
            rows.append((lbl, ci, "Q4 vs Q8"))

    # Group 2: QAT vs PTQ on Gemma 4 E4B
    if "q4_qat_minus_ptq_macro" in qv:
        rows.append(("Gemma 4 E4B (4-bit): QAT − PTQ", qv["q4_qat_minus_ptq_macro"], "QAT vs PTQ"))
    if "q2_qat_minus_ptq_macro" in qv:
        rows.append(("Gemma 4 E4B (2-bit): QAT − PTQ", qv["q2_qat_minus_ptq_macro"], "QAT vs PTQ"))

    # Group 3: 2-bit / 3-bit drop vs Q4
    for fam, pid, lbl in [
        ("gemma-4-e2b", "gemma-4-e2b-qat-q2", "Gemma 4 E2B: QAT-Q2 − Q4"),
        ("gemma-4-e4b", "gemma-4-e4b-qat-q2", "Gemma 4 E4B: QAT-Q2 − Q4"),
        ("qwen35-4b",   "qwen35-4b-q2",       "Qwen3.5 4B: Q2 − Q4"),
        ("qwen35-9b",   "qwen35-9b-q2",       "Qwen3.5 9B: Q2 − Q4"),
        ("qwen35-9b",   "qwen35-9b-q3",       "Qwen3.5 9B: Q3 − Q4"),
    ]:
        ci = (wf.get(fam, {}).get(pid) or {}).get("minus_q4_macro")
        if ci:
            rows.append((lbl, ci, "Low-bit vs Q4"))

    # Group 4: Cross-model iso-VRAM contrasts
    iso_labels = [
        ("qwen4b_q2_vs_e2b_q8",     "Iso-VRAM: Qwen 4B Q2 (2.0G) − E2B Q8 (4.7G)"),
        ("qwen9b_q2_vs_qwen4b_q4",  "Iso-VRAM: Qwen 9B Q2 (4.1G) − Qwen 4B Q4 (2.6G)"),
        ("qwen9b_q2_vs_e4b_qat_q4", "Iso-VRAM: Qwen 9B Q2 (4.1G) − E4B Q4 (3.9G)"),
        ("qwen9b_q3_vs_qwen4b_q8",  "Iso-VRAM: Qwen 9B Q3 (4.5G) − Qwen 4B Q8 (4.3G)"),
        ("qwen9b_q3_vs_e4b_q8",     "Iso-VRAM: Qwen 9B Q3 (4.5G) − E4B Q8 (7.6G)"),
    ]
    for key, lbl in iso_labels:
        if key in iso:
            rows.append((lbl, iso[key]["macro_diff"], "Iso-VRAM"))

    fig, ax = plt.subplots(figsize=(10.8, 0.42 * len(rows) + 1.5))
    y_pos = np.arange(len(rows))[::-1]

    for idx, (y, (lbl, ci, grp)) in enumerate(zip(y_pos, rows)):
        if idx > 0 and rows[idx - 1][2] != grp:
            ax.axhline(y + 0.5, color="#cccccc", linestyle="-", linewidth=0.9)
        mean, lo, hi = ci
        if lo > 0:
            col = "#1b7837"
        elif hi < 0:
            col = "#b2182b"
        else:
            col = "#555555"
        ax.errorbar(
            mean, y, xerr=[[mean - lo], [hi - mean]],
            fmt="o", color=col, ecolor=col, elinewidth=2.0, capsize=3.5, markersize=6.0,
        )
        txt = f"{mean:+.3f} [{lo:+.3f}, {hi:+.3f}]"
        ax.text(max(hi + 0.015, 0.02), y, txt, va="center", ha="left", fontsize=8.4, color=col)

    ax.axvline(0.0, color="#222222", linestyle="--", linewidth=1.1)
    ax.set_yticks(y_pos)
    ax.set_yticklabels([r[0] for r in rows], fontsize=9.0)
    ax.set_xlabel("Paired held-out macro score difference (S = 24 scenarios, 95% CI)")
    ax.set_title("Paired quantization contrasts: 4-bit retention, QAT vs PTQ, 2-bit drop and iso-VRAM")
    ax.set_xlim(-0.62, 0.52)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig4_paired_quant_deltas.png", bbox_inches="tight")
    plt.close(fig)


def fig5_vram_usage(data: dict) -> None:
    runs = data["runs"]
    sweep = (data.get("controlled_speed_sweep") or {}).get("results") or {}
    if not sweep:
        return

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.6), gridspec_kw={"width_ratios": [1.05, 1.15]})

    # Panel A: GGUF weight size vs actual runtime VRAM (65K ctx, 1 slot, f16 KV, MTP on)
    order = [
        ("gemma-4-e2b-qat-q2", "E2B QAT-Q2"),
        ("gemma-4-e2b",        "E2B QAT-Q4"),
        ("gemma-4-e2b-q8",     "E2B Q8_0"),
        ("gemma-4-e4b-qat-q2", "E4B QAT-Q2"),
        ("gemma-4-e4b-ptq-q2", "E4B PTQ-Q2"),
        ("gemma-4-e4b",        "E4B QAT-Q4"),
        ("gemma-4-e4b-ptq-q4", "E4B PTQ-Q4"),
        ("gemma-4-e4b-q8",     "E4B Q8_0"),
        ("qwen35-4b-q2",       "Qwen 4B Q2"),
        ("qwen35-4b",          "Qwen 4B Q4"),
        ("qwen35-4b-q8",       "Qwen 4B Q8_0"),
        ("qwen35-9b-q2",       "Qwen 9B Q2"),
        ("qwen35-9b-q3",       "Qwen 9B Q3"),
        ("qwen35-9b",          "Qwen 9B Q4"),
        ("qwen35-9b-q8",       "Qwen 9B Q8_0"),
    ]
    y = np.arange(len(order))[::-1]
    h = 0.36

    gguf_gibs = [runs[pid]["gguf"]["size_gib"] for pid, _ in order]
    vram_gibs = [sweep[pid]["on_vram"] / 1024.0 for pid, _ in order]
    cols = [FAMILY_COLORS[runs[pid]["family"]] for pid, _ in order]

    ax1.barh(y + h / 2, gguf_gibs, height=h, color="#94a3b8", alpha=0.85, label="GGUF file size (GiB)")
    ax1.barh(y - h / 2, vram_gibs, height=h, color=cols, alpha=0.92, label="Runtime VRAM (MTP on, 65K ctx)")
    for yi, vg in zip(y, vram_gibs):
        ax1.text(vg + 0.14, yi - h / 2, f"{vg:.2f}", va="center", ha="left", fontsize=7.6, color="#1e293b")

    ax1.axvline(4.0, color="#64748b", linestyle=":", linewidth=1.1)
    ax1.axvline(8.0, color="#b91c1c", linestyle="--", linewidth=1.2, alpha=0.8)
    ax1.text(4.08, len(order) - 0.55, "4 GiB", fontsize=7.8, color="#475569", va="top")
    ax1.text(8.08, len(order) - 0.55, "8 GiB GPU", fontsize=7.8, color="#b91c1c", fontweight="bold", va="top")

    ax1.set_yticks(y)
    ax1.set_yticklabels([lbl for _, lbl in order], fontsize=8.4)
    ax1.set_xlim(0, 12.6)
    ax1.set_xlabel("Memory (GiB)")
    ax1.set_title("A. Disk GGUF size vs runtime GPU VRAM (65K ctx, 1 slot)")
    ax1.legend(loc="upper right", fontsize=7.8, frameon=True, framealpha=0.96)

    # Panel B: Accuracy vs actual runtime GPU VRAM Pareto frontier
    curves = [
        ("gemma-4-e2b", ["gemma-4-e2b-qat-q2", "gemma-4-e2b", "gemma-4-e2b-q8"], "-"),
        ("gemma-4-e4b", ["gemma-4-e4b-qat-q2", "gemma-4-e4b", "gemma-4-e4b-q8"], "-"),
        ("gemma-4-e4b", ["gemma-4-e4b-ptq-q2", "gemma-4-e4b-ptq-q4", "gemma-4-e4b-q8"], ":"),
        ("qwen35-4b",   ["qwen35-4b-q2", "qwen35-4b", "qwen35-4b-q8"], "-"),
        ("qwen35-9b",   ["qwen35-9b-q2", "qwen35-9b-q3", "qwen35-9b", "qwen35-9b-q8"], "-"),
    ]
    for fam, ids, ls in curves:
        pts = [(sweep[i]["on_vram"] / 1024.0, runs[i]["macro_ci"][0]) for i in ids if i in sweep]
        ax2.plot([p[0] for p in pts], [p[1] for p in pts], linestyle=ls, color=FAMILY_COLORS[fam], alpha=0.55, linewidth=1.6)

    # Runtime VRAM Pareto frontier
    all_pts = sorted(
        [(sweep[k]["on_vram"] / 1024.0, runs[k]["macro_ci"][0], k) for k in runs if k in sweep],
        key=lambda t: (t[0], -t[1]),
    )
    pareto = []
    best_y = -1.0
    for xv, yv, k in all_pts:
        if yv > best_y + 1e-6:
            pareto.append((xv, yv, k))
            best_y = yv
    ax2.plot(
        [p[0] for p in pareto], [p[1] for p in pareto],
        color="#222222", linestyle="--", linewidth=2.0, alpha=0.75,
        label="Runtime VRAM Pareto frontier", zorder=2,
    )

    vram_offsets = {
        "gemma-4-e2b-qat-q2": (8, -4),
        "gemma-4-e2b":        (-36, 12),
        "gemma-4-e2b-q8":     (-24, -18),
        "gemma-4-e4b-qat-q2": (8, -10),
        "gemma-4-e4b-ptq-q2": (8, 5),
        "gemma-4-e4b":        (-96, 6),
        "gemma-4-e4b-ptq-q4": (8, -6),
        "gemma-4-e4b-q8":     (8, 2),
        "qwen35-4b-q2":       (8, -4),
        "qwen35-4b":          (-94, 6),
        "qwen35-4b-q8":       (8, -4),
        "qwen35-9b-q2":       (8, -14),
        "qwen35-9b-q3":       (-102, 6),
        "qwen35-9b":          (-34, 10),
        "qwen35-9b-q8":       (-68, -18),
    }
    short_names = dict(order)
    plotted_fams = set()
    for pid, _ in order:
        fam = runs[pid]["family"]
        xv = sweep[pid]["on_vram"] / 1024.0
        yv = runs[pid]["macro_ci"][0]
        is_ptq_alt = pid in ("gemma-4-e4b-ptq-q2", "gemma-4-e4b-ptq-q4")
        lbl = FAMILY_LABELS[fam] if (fam not in plotted_fams and not is_ptq_alt) else None
        if lbl:
            plotted_fams.add(fam)
        ax2.scatter(
            [xv], [yv], s=74, color=FAMILY_COLORS[fam],
            facecolors="white" if is_ptq_alt else FAMILY_COLORS[fam],
            edgecolors=FAMILY_COLORS[fam], linewidths=1.7, zorder=4, label=lbl,
        )
        dx, dy = vram_offsets.get(pid, (6, 4))
        ax2.annotate(
            f"{short_names[pid]} ({yv:.3f})",
            xy=(xv, yv), xytext=(dx, dy), textcoords="offset points",
            fontsize=7.9, color="#222222",
        )

    ax2.axvline(4.0, color="#64748b", linestyle=":", linewidth=1.1)
    ax2.axvline(8.0, color="#b91c1c", linestyle="--", linewidth=1.2, alpha=0.8)
    ax2.text(4.08, 0.99, "4 GiB", fontsize=7.8, color="#475569", va="top")
    ax2.text(8.08, 0.99, "8 GiB GPU", fontsize=7.8, color="#b91c1c", fontweight="bold", va="top")

    ax2.set_xlim(1.0, 11.7)
    ax2.set_ylim(0.12, 1.02)
    ax2.set_xlabel("Measured runtime GPU VRAM (GiB, 65K ctx, 1 slot, MTP on)")
    ax2.set_ylabel("Held-out macro score")
    ax2.set_title("B. Accuracy vs actual runtime GPU VRAM")
    ax2.legend(loc="lower right", fontsize=7.9, frameon=True, framealpha=0.94)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig5_vram_usage.png", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    setup_style()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    data = json.loads(SUMMARY_PATH.read_text())
    fig1_degradation(data)
    fig2_iso_vram_frontier(data)
    fig3_throughput_and_mtp(data)
    fig4_paired_deltas(data)
    fig5_vram_usage(data)
    print("Generated 5 figures in", FIG_DIR)


if __name__ == "__main__":
    main()
