#!/usr/bin/env python3
"""Generate per-model detail markdown files for the final evaluation study.

Reads docs/research/final-evaluation/analysis_summary.json and the verified raw
run directories under docs/research/final-evaluation/raw/ to write:
  - gemma-4-e2b.md
  - gemma-4-e4b.md
  - qwen35-4b.md
  - qwen35-9b.md
"""

from __future__ import annotations

import json
import pathlib
import statistics

ROOT = pathlib.Path(__file__).resolve().parent
RAW = ROOT / "raw"
SUMMARY = json.loads((ROOT / "analysis_summary.json").read_text())

MODELS = [
    ("gemma-4-e2b", "Gemma 4 E2B"),
    ("gemma-4-e4b", "Gemma 4 E4B"),
    ("qwen35-4b", "Qwen3.5 4B"),
    ("qwen35-9b", "Qwen3.5 9B"),
]
HO_CONDS = ["baseline", "prompt", "skill", "rag", "harness", "fine-tuning"]
DEV_CONDS = ["baseline", "prompt", "skill", "rag", "harness", "fine-tuning", "empty-rag"]

VAL_SCENARIOS = {
    "antiaffinity-unschedulable",
    "configmap-missing-key",
    "container-crash-loop",
    "dns-name-resolution",
    "hostpath-fsgroup",
    "missing-rbac-binding",
    "stale-image-ifnotpresent",
    "unschedulable-cpu-request",
}


def load_run_dir(phase: str, model: str, cond: str) -> pathlib.Path:
    cond_dir = RAW / phase / model / cond
    runs = sorted(p for p in cond_dir.iterdir() if p.is_dir() and (p / "results.json").exists())
    assert len(runs) == 1, f"Expected 1 run in {cond_dir}, found {len(runs)}"
    return runs[0]


def scan_run_attempts(rdir: pathlib.Path) -> tuple[dict[str, int], dict[str, list[float]]]:
    """Scan attempt JSONs for termination modes, tool use, Harness checks, and per-scenario scores."""
    stats = {
        "attempts": 0,
        "early_stop": 0,
        "turn_limit": 0,
        "turn_limit_full": 0,
        "timeout_or_token": 0,
        "load_skill_att": 0,
        "load_ref_att": 0,
        "search_docs_att": 0,
        "check_fired_att": 0,
        "check_fired_full": 0,
    }
    by_sc: dict[str, list[float]] = {}
    for f in sorted(rdir.glob("*/*/00*.json")):
        d = json.loads(f.read_text())
        stats["attempts"] += 1
        ag = d.get("agent") or {}
        gr = d.get("grading") or {}
        sc = d.get("scenario_id") or f.parent.parent.name
        score = float(gr.get("score", 0.0))
        by_sc.setdefault(sc, []).append(score)
        term = ag.get("termination", "")
        if term == "completed":
            if score < 1.0:
                stats["early_stop"] += 1
        elif term == "turn_limit":
            stats["turn_limit"] += 1
            if score >= 1.0:
                stats["turn_limit_full"] += 1
        else:
            stats["timeout_or_token"] += 1

        tcalls = ag.get("tool_calls") or []
        names = {
            (tc.get("call") or {}).get("name", "") if isinstance(tc, dict) else ""
            for tc in tcalls
        }
        if "load_skill" in names:
            stats["load_skill_att"] += 1
        if "load_reference" in names:
            stats["load_ref_att"] += 1
        if "search_docs" in names:
            stats["search_docs_att"] += 1

        msgs = ag.get("messages") or []
        fired = any(
            m.get("role") == "user"
            and isinstance(m.get("content"), str)
            and "before you finish" in m["content"].lower()
            for m in msgs
        )
        if fired:
            stats["check_fired_att"] += 1
            if score >= 1.0:
                stats["check_fired_full"] += 1
    return stats, by_sc


def fmt_signed(v: float, digits: int = 3) -> str:
    s = f"{abs(v):.{digits}f}"
    return f"+{s}" if v >= 0 else f"−{s}"


def fmt_ci(ci: list[float], digits: int = 3, signed: bool = False) -> str:
    mean, lo, hi = ci
    if signed:
        return f"{fmt_signed(mean, digits)} [{fmt_signed(lo, digits)}, {fmt_signed(hi, digits)}]"
    return f"{mean:.{digits}f} [{lo:.{digits}f}, {hi:.{digits}f}]"


def build_model_doc(model: str, label: str) -> str:
    runs = SUMMARY["runs"]
    ho_runs = {c: runs[f"held-out/{model}/{c}"] for c in HO_CONDS}

    ho_scenario_scores: dict[str, dict[str, list[float]]] = {}
    ho_tool_stats: dict[str, dict[str, int]] = {}
    for cond in HO_CONDS:
        rdir = load_run_dir("held-out", model, cond)
        stats, by_sc = scan_run_attempts(rdir)
        ho_tool_stats[cond] = stats
        ho_scenario_scores[cond] = by_sc

    dev_scenario_scores: dict[str, dict[str, float]] = {}
    for cond in DEV_CONDS:
        rdir = load_run_dir("development", model, cond)
        _, by_sc = scan_run_attempts(rdir)
        dev_scenario_scores[cond] = {sc: statistics.mean(vals) for sc, vals in by_sc.items()}

    ho_scenarios = sorted(ho_scenario_scores["baseline"].keys())
    dev_all = sorted(dev_scenario_scores["baseline"].keys())
    dev_train = [s for s in dev_all if s not in VAL_SCENARIOS]
    dev_val = [s for s in dev_all if s in VAL_SCENARIOS]

    lines: list[str] = [
        f"# Final evaluation details: {label}",
        "",
        f"Per-condition metrics, paired differences and per-scenario tables behind the [final evaluation study](README.md) for {label}, generated by `python3 generate_details.py` from `analysis_summary.json` and `raw/`. Intervals are 95% percentile bootstraps over scenarios (10,000 resamples).",
        "",
        "## Held-out condition summary",
        "",
        "24 unseen held-out scenarios, 5 repetitions per scenario (120 attempts per row).",
        "",
        "| Condition | Macro [95% CI] | Full repair [95% CI] | Full / Part / Zero | 5/5 · 1–4/5 · 0/5 | Turns | Calls | Tokens | Inf. time | Early stop | Turn limit (full) | Direct cost |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]

    best_macro = max(ho_runs[c]["macro_ci"][0] for c in HO_CONDS)
    for c in HO_CONDS:
        m = ho_runs[c]
        ts = ho_tool_stats[c]
        is_best = abs(m["macro_ci"][0] - best_macro) < 1e-9
        cname = f"**{c}**" if is_best else c
        macro_s = fmt_ci(m["macro_ci"])
        if is_best:
            macro_s = f"**{macro_s}**"
        full_s = f"{m['full_ci'][0]*100:.1f}% [{m['full_ci'][1]*100:.1f}, {m['full_ci'][2]*100:.1f}]"
        fpz = f"{m['n_full']} / {m['n_part']} / {m['n_zero']}"
        cons = f"{m['c_all']} · {m['c_some']} · {m['c_none']}"
        tl = f"{ts['turn_limit']} ({ts['turn_limit_full']})" if ts["turn_limit"] else "0"
        lines.append(
            f"| {cname} | {macro_s} | {full_s} | {fpz} | {cons} | {m['mean_turns']:.1f} | {m['mean_calls']:.1f} | "
            f"{m['mean_tokens']/1000:.1f}K | {m['mean_inference_s']:.1f} s | {ts['early_stop']} | {tl} | ${m['cost_usd']:.2f} |"
        )

    lines.extend([
        "",
        "Tool and completion-check activity across the 120 held-out attempts:",
        "",
        "| Condition | `load_skill` attempts | `load_reference` attempts | `search_docs` attempts | Completion check fired (full) |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for c in ["skill", "rag", "harness"]:
        ts = ho_tool_stats[c]
        ls = f"{ts['load_skill_att']}/120 ({ts['load_skill_att']*100/120:.0f}%)" if c in ("skill", "harness") else "—"
        lr = f"{ts['load_ref_att']}/120 ({ts['load_ref_att']*100/120:.0f}%)" if c in ("skill", "harness") else "—"
        sd = f"{ts['search_docs_att']}/120 ({ts['search_docs_att']*100/120:.0f}%)" if c in ("rag", "harness") else "—"
        chk = f"{ts['check_fired_att']}/120 ({ts['check_fired_full']})" if c == "harness" else "—"
        lines.append(f"| {c} | {ls} | {lr} | {sd} | {chk} |")

    lines.extend([
        "",
        "## Held-out paired differences",
        "",
        "Per-scenario mean differences across the 24 held-out scenarios (bold indicates a 95% interval excluding zero).",
        "",
        "| Comparison | Macro difference [95% CI] | Full-repair difference [95% CI] | Tool-call difference [95% CI] | Token difference [95% CI] |",
        "| --- | --- | --- | --- | --- |",
    ])
    for item in SUMMARY["held_out_paired"]:
        plabel = item["comparison"]
        if plabel == "Skill − RAG":
            plabel = "*Skill − RAG (descriptive)*"
        p = item["per_model"][model]
        m_ci = p["macro_ci"]
        f_ci = p["full_ci"]
        c_ci = p["calls_ci"]
        t_ci = p["tokens_ci"]

        m_str = fmt_ci(m_ci, signed=True)
        if m_ci[1] > 0 or m_ci[2] < 0:
            m_str = f"**{m_str}**"
        f_str = f"{fmt_signed(f_ci[0]*100, 1)} pp [{fmt_signed(f_ci[1]*100, 1)}, {fmt_signed(f_ci[2]*100, 1)}]"
        if f_ci[1] > 0 or f_ci[2] < 0:
            f_str = f"**{f_str}**"
        c_str = fmt_ci(c_ci, digits=1, signed=True)
        t_str = f"{fmt_signed(t_ci[0]/1000, 1)}K [{fmt_signed(t_ci[1]/1000, 1)}K, {fmt_signed(t_ci[2]/1000, 1)}K]"
        lines.append(f"| {plabel} | {m_str} | {f_str} | {c_str} | {t_str} |")

    lines.extend([
        "",
        "## Held-out scenarios (24 unseen × 5 repetitions)",
        "",
        "Mean score per scenario, with full repairs out of 5 attempts in brackets.",
        "",
        "| Scenario | Baseline | Prompt | Skill | RAG | Harness | Fine-tuning |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for sc in ho_scenarios:
        cells = []
        for c in HO_CONDS:
            vals = ho_scenario_scores[c][sc]
            mean_v = statistics.mean(vals)
            full_k = sum(1 for v in vals if v >= 1.0)
            cells.append(f"{mean_v:.2f} ({full_k}/5)")
        lines.append(f"| `{sc}` | " + " | ".join(cells) + " |")

    macro_row = [f"**{ho_runs[c]['macro_ci'][0]:.3f}**" for c in HO_CONDS]
    lines.append("| **Macro mean** | " + " | ".join(macro_row) + " |")

    lines.extend([
        "",
        "## Development scenarios (46 × 1 repetition)",
        "",
        "Single-attempt comparison scores split into the 38 scenarios covered by LoRA training trajectories and the 8 excluded validation scenarios.",
        "",
        "### Trained-on subset (38 scenarios)",
        "",
        "| Scenario | Baseline | Prompt | Skill | RAG | Harness | Fine-tuning | Empty-RAG |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for sc in dev_train:
        cells = [f"{dev_scenario_scores[c][sc]:.2f}" for c in DEV_CONDS]
        lines.append(f"| `{sc}` | " + " | ".join(cells) + " |")
    train_means = [f"**{statistics.mean(dev_scenario_scores[c][s] for s in dev_train):.3f}**" for c in DEV_CONDS]
    lines.append("| **Mean (38 trained-on)** | " + " | ".join(train_means) + " |")

    lines.extend([
        "",
        "### Excluded validation subset (8 scenarios)",
        "",
        "| Scenario | Baseline | Prompt | Skill | RAG | Harness | Fine-tuning | Empty-RAG |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for sc in dev_val:
        cells = [f"{dev_scenario_scores[c][sc]:.2f}" for c in DEV_CONDS]
        lines.append(f"| `{sc}` | " + " | ".join(cells) + " |")
    val_means = [f"**{statistics.mean(dev_scenario_scores[c][s] for s in dev_val):.3f}**" for c in DEV_CONDS]
    all_means = [f"**{statistics.mean(dev_scenario_scores[c][s] for s in dev_all):.3f}**" for c in DEV_CONDS]
    lines.append("| **Mean (8 validation)** | " + " | ".join(val_means) + " |")
    lines.append("| **Mean (all 46 dev)** | " + " | ".join(all_means) + " |")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    for model, label in MODELS:
        out = ROOT / f"{model}.md"
        out.write_text(build_model_doc(model, label))
        print(f"Wrote {out.relative_to(ROOT.parent.parent.parent)}")


if __name__ == "__main__":
    main()
