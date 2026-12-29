#!/usr/bin/env python3
"""Reproducible statistical analysis for the post-hoc held-out diagnostic controls.

Reads the 10 diagnostic runs under docs/research/final-evaluation-diagnostics/raw/
alongside the frozen held-out anchors in docs/research/final-evaluation/raw/held-out/
and computes:
  - Integrity check across all 10 runs (1,200 attempts, zero unrecovered infra errors)
  - Control A (empty-rag, 4 models): 3-way held-out RAG decomposition
    (Prompt -> Empty-RAG -> Full RAG) with 10,000-resample 95% percentile bootstrap CIs
  - Control B (rag-check, 4 models): skill-free Harness ablation
    (Prompt, Skill, RAG, Harness, RAG+check) with paired CIs and stopping/tool telemetry
  - Control C (turn-cap-100, 2 models): doubled turn/call cap (max_turns=100,
    max_tool_calls=200) on Gemma 4 E2B fine-tuned and Qwen3.5 4B prompt, including
    50-turn vs 100-turn paired CIs, termination-mode shifts, and >50-turn rescue counts
  - Per-scenario tables, token/KV-cache accounting, and MTP throughput ledger

Saves structured JSON to docs/research/final-evaluation-diagnostics/analysis_summary.json.
"""

from __future__ import annotations

import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = next(p for p in Path(__file__).resolve().parents if (p / ".git").exists())
FINAL_RAW = REPO_ROOT / "docs" / "research" / "final-evaluation" / "raw" / "held-out"
DIAG_RAW = REPO_ROOT / "docs" / "research" / "final-evaluation-diagnostics" / "raw"
OUT_JSON = REPO_ROOT / "docs" / "research" / "final-evaluation-diagnostics" / "analysis_summary.json"

MODELS = ["gemma-4-e2b", "gemma-4-e4b", "qwen35-4b", "qwen35-9b"]
MODEL_DISPLAY = {
    "gemma-4-e2b": "Gemma 4 E2B",
    "gemma-4-e4b": "Gemma 4 E4B",
    "qwen35-4b": "Qwen3.5 4B",
    "qwen35-9b": "Qwen3.5 9B",
}


def boot_ci(vals: list[float], n_resamples: int = 10000, seed: int = 42) -> list[float]:
    k = len(vals)
    if k == 0:
        return [0.0, 0.0, 0.0]
    try:
        import numpy as np

        arr = np.asarray(vals, dtype=float)
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, k, size=(n_resamples, k))
        means = np.sort(arr[idx].mean(axis=1))
        return [
            float(arr.mean()),
            float(means[int(0.025 * n_resamples)]),
            float(means[int(0.975 * n_resamples)]),
        ]
    except ImportError:
        mean = sum(vals) / k
        rng = random.Random(seed)
        samples = sorted(sum(vals[rng.randrange(k)] for _ in range(k)) / k for _ in range(n_resamples))
        return [mean, samples[int(0.025 * n_resamples)], samples[int(0.975 * n_resamples)]]


def find_run_dir(parent: Path) -> Path:
    if (parent / "results.json").exists():
        return parent
    rdirs = sorted(p for p in parent.iterdir() if p.is_dir() and (p / "results.json").exists())
    if not rdirs:
        raise FileNotFoundError(f"No results.json under {parent}")
    return rdirs[-1]


def classify_termination(d: dict[str, Any], score: float) -> str:
    ag = d.get("agent") or {}
    err = str(d.get("error") or ag.get("error") or "")
    term = ag.get("termination")
    if isinstance(term, dict):
        reason = str(term.get("reason") or term.get("kind") or "")
    else:
        reason = str(term or "")
    if "deadline exceeded" in err.lower():
        return "timeout_1800s"
    if err and not d.get("grading"):
        return "infra_error"
    low = reason.lower()
    if "turn" in low or "limit" in low or "tool_call" in low:
        return "turn_limit_solved" if score >= 1.0 else "turn_limit_unsolved"
    if score >= 1.0:
        return "clean_solved"
    return "early_stop_unsolved"


def load_run(parent: Path) -> dict[str, Any]:
    rdir = find_run_dir(parent)
    files = sorted(rdir.glob("*/*/00*.json"))
    if len(files) != 120:
        raise ValueError(f"Expected 120 attempts in {rdir}, found {len(files)}")

    by_sc: dict[str, list[dict[str, Any]]] = defaultdict(list)
    term_counts: Counter[str] = Counter()
    tool_counts: Counter[str] = Counter()
    tool_att_used: Counter[str] = Counter()
    turns_list: list[int] = []
    calls_list: list[int] = []
    tok_prompt = tok_cached = tok_gen = tok_total = 0
    prefill_n = pred_n = draft_n = draft_acc = 0
    prefill_ms = pred_ms = 0.0
    solved_gt50 = 0
    turns_on_solved: list[int] = []
    infra_errors = 0
    agent_errors = 0
    duration_s: list[float] = []

    for f in files:
        d = json.loads(f.read_text())
        sc = d.get("scenario_id") or f.parent.parent.name
        gr = d.get("grading") or {}
        ag = d.get("agent") or {}
        tu = ag.get("token_usage") or {}
        score = float(gr.get("score", 0.0))
        turns = int(ag.get("turns") or 0)
        calls = int(ag.get("tool_call_count") or len(ag.get("tool_calls") or []))
        dur = float(ag.get("duration_seconds") or 0.0)

        err = d.get("error") or ag.get("error")
        ek = (ag.get("error_kind") or d.get("error_kind") or "").lower()
        if ek == "inference_error" or (err and not gr):
            infra_errors += 1
        elif err:
            agent_errors += 1

        tcat = classify_termination(d, score)
        term_counts[tcat] += 1
        if score >= 1.0:
            turns_on_solved.append(turns)
            if turns > 50:
                solved_gt50 += 1

        used_tools_here: set[str] = set()
        for tc in ag.get("tool_calls") or []:
            fn = ((tc.get("call") or {}).get("name") or tc.get("name") or "").strip()
            if fn:
                tool_counts[fn] += 1
                used_tools_here.add(fn)
        for fn in used_tools_here:
            tool_att_used[fn] += 1

        pt = int(tu.get("prompt_tokens") or 0)
        ct = int(tu.get("completion_tokens") or 0)
        ca = int(tu.get("cached_tokens") or 0)
        tt = int(tu.get("total_tokens") or (pt + ct))
        tok_prompt += pt
        tok_cached += ca
        tok_gen += ct
        tok_total += tt

        for resp in ag.get("responses") or []:
            tm = (resp.get("response") or {}).get("timings") or {}
            prefill_n += int(tm.get("prompt_n") or 0)
            pred_n += int(tm.get("predicted_n") or 0)
            draft_n += int(tm.get("draft_n") or 0)
            draft_acc += int(tm.get("draft_n_accepted") or 0)
            prefill_ms += float(tm.get("prompt_ms") or 0.0)
            pred_ms += float(tm.get("predicted_ms") or 0.0)

        turns_list.append(turns)
        calls_list.append(calls)
        duration_s.append(dur)
        by_sc[sc].append({"score": score, "full": 1.0 if score >= 1.0 else 0.0, "turns": turns, "calls": calls, "tokens": tt, "term": tcat})

    scenarios = sorted(by_sc.keys())
    if len(scenarios) != 24:
        raise ValueError(f"Expected 24 scenarios in {rdir}, found {len(scenarios)}")

    sc_macro = {sc: sum(x["score"] for x in by_sc[sc]) / len(by_sc[sc]) for sc in scenarios}
    sc_full = {sc: sum(x["full"] for x in by_sc[sc]) / len(by_sc[sc]) for sc in scenarios}
    sc_turns = {sc: sum(x["turns"] for x in by_sc[sc]) / len(by_sc[sc]) for sc in scenarios}
    sc_tokens = {sc: sum(x["tokens"] for x in by_sc[sc]) / len(by_sc[sc]) for sc in scenarios}

    n_full = sum(1 for sc in scenarios for x in by_sc[sc] if x["score"] >= 1.0)
    n_part = sum(1 for sc in scenarios for x in by_sc[sc] if 0.0 < x["score"] < 1.0)
    n_zero = sum(1 for sc in scenarios for x in by_sc[sc] if x["score"] <= 0.0)
    c_all = sum(1 for sc in scenarios if all(x["score"] >= 1.0 for x in by_sc[sc]))
    c_none = sum(1 for sc in scenarios if all(x["score"] < 1.0 for x in by_sc[sc]))
    c_some = 24 - c_all - c_none

    sv_path = rdir / "server-vast.json"
    sv = json.loads(sv_path.read_text()) if sv_path.exists() else {}

    return {
        "run_dir": str(rdir.relative_to(REPO_ROOT)),
        "attempts": len(files),
        "infra_errors": infra_errors,
        "agent_errors": agent_errors,
        "macro_ci": boot_ci([sc_macro[sc] for sc in scenarios]),
        "full_ci": boot_ci([sc_full[sc] for sc in scenarios]),
        "n_full": n_full,
        "n_part": n_part,
        "n_zero": n_zero,
        "c_all": c_all,
        "c_some": c_some,
        "c_none": c_none,
        "mean_turns": sum(turns_list) / len(turns_list),
        "mean_calls": sum(calls_list) / len(calls_list),
        "mean_tokens": tok_total / len(files),
        "mean_duration_s": sum(duration_s) / len(duration_s),
        "tokens": {
            "total": tok_total,
            "prompt": tok_prompt,
            "cached": tok_cached,
            "cache_hit_pct": 100.0 * tok_cached / max(1, tok_prompt),
            "new_prefill": prefill_n,
            "generated": tok_gen,
            "draft_n": draft_n,
            "draft_acc": draft_acc,
            "mtp_acc_pct": 100.0 * draft_acc / max(1, draft_n),
            "prefill_tps": prefill_n / max(1e-6, prefill_ms / 1000.0),
            "decode_tps": pred_n / max(1e-6, pred_ms / 1000.0),
            "prefill_slot_h": prefill_ms / 3.6e6,
            "decode_slot_h": pred_ms / 3.6e6,
        },
        "terminations": dict(term_counts),
        "tool_calls": dict(tool_counts),
        "tool_attempts_used": dict(tool_att_used),
        "solved_gt50_turns": solved_gt50,
        "mean_turns_when_solved": sum(turns_on_solved) / len(turns_on_solved) if turns_on_solved else 0.0,
        "max_turns_when_solved": max(turns_on_solved) if turns_on_solved else 0,
        "per_scenario_macro": sc_macro,
        "per_scenario_full": sc_full,
        "per_scenario_turns": sc_turns,
        "per_scenario_tokens": sc_tokens,
        "server": {
            "build": sv.get("build"),
            "gpu": sv.get("gpu") or (sv.get("instance") or {}).get("gpu_name"),
            "slots": sv.get("slots"),
        },
    }


def paired_diff(run_a: dict[str, Any], run_b: dict[str, Any], key: str = "per_scenario_macro") -> list[float]:
    scs = sorted(run_a[key].keys())
    return boot_ci([run_a[key][sc] - run_b[key][sc] for sc in scs])


def mean_across_models(runs: list[dict[str, Any]], key: str = "per_scenario_macro") -> list[float]:
    scs = sorted(runs[0][key].keys())
    vals = [sum(r[key][sc] for r in runs) / len(runs) for sc in scs]
    return boot_ci(vals)


def paired_mean_diff(runs_a: list[dict[str, Any]], runs_b: list[dict[str, Any]], key: str = "per_scenario_macro") -> list[float]:
    scs = sorted(runs_a[0][key].keys())
    diffs = [
        (sum(r[key][sc] for r in runs_a) - sum(r[key][sc] for r in runs_b)) / len(runs_a)
        for sc in scs
    ]
    return boot_ci(diffs)


def main() -> None:
    # Load frozen held-out anchors
    anchors: dict[str, dict[str, Any]] = {m: {} for m in MODELS}
    for m in MODELS:
        for cond in ("baseline", "prompt", "skill", "rag", "harness", "fine-tuning"):
            anchors[m][cond] = load_run(FINAL_RAW / m / cond)

    # Load all 10 new diagnostic runs
    diag: dict[str, dict[str, Any]] = {
        "empty-rag": {m: load_run(DIAG_RAW / "empty-rag" / m) for m in MODELS},
        "rag-check": {m: load_run(DIAG_RAW / "rag-check" / m) for m in MODELS},
        "turn-cap-100": {
            "gemma-4-e2b-ft": load_run(DIAG_RAW / "turn-cap-100" / "gemma-4-e2b-ft"),
            "qwen35-4b-prompt": load_run(DIAG_RAW / "turn-cap-100" / "qwen35-4b-prompt"),
        },
    }

    # Control A: Empty-RAG held-out decomposition
    ctrl_a: dict[str, Any] = {"per_model": {}, "four_model_mean": {}}
    for m in MODELS:
        p, e, r = anchors[m]["prompt"], diag["empty-rag"][m], anchors[m]["rag"]
        ctrl_a["per_model"][m] = {
            "prompt": p["macro_ci"],
            "empty_rag": e["macro_ci"],
            "rag": r["macro_ci"],
            "empty_minus_prompt": paired_diff(e, p),
            "rag_minus_empty": paired_diff(r, e),
            "rag_minus_prompt": paired_diff(r, p),
            "full_empty_minus_prompt": paired_diff(e, p, "per_scenario_full"),
            "full_rag_minus_empty": paired_diff(r, e, "per_scenario_full"),
            "search_docs_att_empty": e["tool_attempts_used"].get("search_docs", 0),
            "search_docs_calls_empty": e["tool_calls"].get("search_docs", 0),
            "search_docs_att_rag": r["tool_attempts_used"].get("search_docs", 0),
            "search_docs_calls_rag": r["tool_calls"].get("search_docs", 0),
        }
    ctrl_a["four_model_mean"] = {
        "prompt": mean_across_models([anchors[m]["prompt"] for m in MODELS]),
        "empty_rag": mean_across_models([diag["empty-rag"][m] for m in MODELS]),
        "rag": mean_across_models([anchors[m]["rag"] for m in MODELS]),
        "empty_minus_prompt": paired_mean_diff([diag["empty-rag"][m] for m in MODELS], [anchors[m]["prompt"] for m in MODELS]),
        "rag_minus_empty": paired_mean_diff([anchors[m]["rag"] for m in MODELS], [diag["empty-rag"][m] for m in MODELS]),
        "rag_minus_prompt": paired_mean_diff([anchors[m]["rag"] for m in MODELS], [anchors[m]["prompt"] for m in MODELS]),
        "full_empty_minus_prompt": paired_mean_diff([diag["empty-rag"][m] for m in MODELS], [anchors[m]["prompt"] for m in MODELS], "per_scenario_full"),
        "full_rag_minus_empty": paired_mean_diff([anchors[m]["rag"] for m in MODELS], [diag["empty-rag"][m] for m in MODELS], "per_scenario_full"),
    }

    # Control B: Skill-free Harness (rag-check) ablation
    ctrl_b: dict[str, Any] = {"per_model": {}, "four_model_mean": {}}
    for m in MODELS:
        p, s, r, h, rc = (
            anchors[m]["prompt"],
            anchors[m]["skill"],
            anchors[m]["rag"],
            anchors[m]["harness"],
            diag["rag-check"][m],
        )
        ctrl_b["per_model"][m] = {
            "prompt": p["macro_ci"],
            "skill": s["macro_ci"],
            "rag": r["macro_ci"],
            "harness": h["macro_ci"],
            "rag_check": rc["macro_ci"],
            "rag_check_minus_rag": paired_diff(rc, r),
            "rag_check_minus_harness": paired_diff(rc, h),
            "harness_minus_rag_check": paired_diff(h, rc),
            "rag_check_minus_prompt": paired_diff(rc, p),
            "rag_check_minus_baseline": paired_diff(rc, anchors[m]["baseline"]),
            "full_rag_check_minus_harness": paired_diff(rc, h, "per_scenario_full"),
            "full_rag_check_minus_rag": paired_diff(rc, r, "per_scenario_full"),
            "tokens_ratio_rc_vs_harness": rc["mean_tokens"] / max(1.0, h["mean_tokens"]),
            "tokens_ratio_rc_vs_rag": rc["mean_tokens"] / max(1.0, r["mean_tokens"]),
        }
    ctrl_b["four_model_mean"] = {
        "baseline": mean_across_models([anchors[m]["baseline"] for m in MODELS]),
        "prompt": mean_across_models([anchors[m]["prompt"] for m in MODELS]),
        "skill": mean_across_models([anchors[m]["skill"] for m in MODELS]),
        "rag": mean_across_models([anchors[m]["rag"] for m in MODELS]),
        "harness": mean_across_models([anchors[m]["harness"] for m in MODELS]),
        "rag_check": mean_across_models([diag["rag-check"][m] for m in MODELS]),
        "rag_check_minus_rag": paired_mean_diff([diag["rag-check"][m] for m in MODELS], [anchors[m]["rag"] for m in MODELS]),
        "rag_check_minus_harness": paired_mean_diff([diag["rag-check"][m] for m in MODELS], [anchors[m]["harness"] for m in MODELS]),
        "harness_minus_rag_check": paired_mean_diff([anchors[m]["harness"] for m in MODELS], [diag["rag-check"][m] for m in MODELS]),
        "rag_check_minus_prompt": paired_mean_diff([diag["rag-check"][m] for m in MODELS], [anchors[m]["prompt"] for m in MODELS]),
        "rag_check_minus_baseline": paired_mean_diff([diag["rag-check"][m] for m in MODELS], [anchors[m]["baseline"] for m in MODELS]),
        "full_rag_check_minus_harness": paired_mean_diff([diag["rag-check"][m] for m in MODELS], [anchors[m]["harness"] for m in MODELS], "per_scenario_full"),
        "full_rag_check_minus_rag": paired_mean_diff([diag["rag-check"][m] for m in MODELS], [anchors[m]["rag"] for m in MODELS], "per_scenario_full"),
    }

    # Control C: 100-turn cap
    e2b_ft_50 = anchors["gemma-4-e2b"]["fine-tuning"]
    e2b_ft_100 = diag["turn-cap-100"]["gemma-4-e2b-ft"]
    q4_p_50 = anchors["qwen35-4b"]["prompt"]
    q4_p_100 = diag["turn-cap-100"]["qwen35-4b-prompt"]
    ctrl_c = {
        "gemma-4-e2b-ft": {
            "cap_50": e2b_ft_50["macro_ci"],
            "cap_100": e2b_ft_100["macro_ci"],
            "delta_100_minus_50": paired_diff(e2b_ft_100, e2b_ft_50),
            "full_delta_100_minus_50": paired_diff(e2b_ft_100, e2b_ft_50, "per_scenario_full"),
            "delta_vs_prompt_50": paired_diff(e2b_ft_100, anchors["gemma-4-e2b"]["prompt"]),
            "delta_vs_rag_50": paired_diff(e2b_ft_100, anchors["gemma-4-e2b"]["rag"]),
            "delta_vs_harness_50": paired_diff(e2b_ft_100, anchors["gemma-4-e2b"]["harness"]),
            "turns_50_vs_100": [e2b_ft_50["mean_turns"], e2b_ft_100["mean_turns"]],
            "tokens_50_vs_100": [e2b_ft_50["mean_tokens"], e2b_ft_100["mean_tokens"]],
            "solved_gt50_turns": e2b_ft_100["solved_gt50_turns"],
        },
        "qwen35-4b-prompt": {
            "cap_50": q4_p_50["macro_ci"],
            "cap_100": q4_p_100["macro_ci"],
            "delta_100_minus_50": paired_diff(q4_p_100, q4_p_50),
            "full_delta_100_minus_50": paired_diff(q4_p_100, q4_p_50, "per_scenario_full"),
            "delta_vs_baseline_50": paired_diff(q4_p_100, anchors["qwen35-4b"]["baseline"]),
            "delta_vs_rag_50": paired_diff(q4_p_100, anchors["qwen35-4b"]["rag"]),
            "delta_vs_rag_check_50": paired_diff(q4_p_100, diag["rag-check"]["qwen35-4b"]),
            "turns_50_vs_100": [q4_p_50["mean_turns"], q4_p_100["mean_turns"]],
            "tokens_50_vs_100": [q4_p_50["mean_tokens"], q4_p_100["mean_tokens"]],
            "solved_gt50_turns": q4_p_100["solved_gt50_turns"],
        },
    }

    # Totals across all 10 diagnostic runs
    all_diag_runs = (
        [diag["empty-rag"][m] for m in MODELS]
        + [diag["rag-check"][m] for m in MODELS]
        + [e2b_ft_100, q4_p_100]
    )
    totals = {
        "runs": len(all_diag_runs),
        "attempts": sum(r["attempts"] for r in all_diag_runs),
        "infra_errors": sum(r["infra_errors"] for r in all_diag_runs),
        "agent_errors": sum(r["agent_errors"] for r in all_diag_runs),
        "total_tokens": sum(r["tokens"]["total"] for r in all_diag_runs),
        "prompt_tokens": sum(r["tokens"]["prompt"] for r in all_diag_runs),
        "cached_tokens": sum(r["tokens"]["cached"] for r in all_diag_runs),
        "new_prefill_tokens": sum(r["tokens"]["new_prefill"] for r in all_diag_runs),
        "generated_tokens": sum(r["tokens"]["generated"] for r in all_diag_runs),
        "draft_n": sum(r["tokens"]["draft_n"] for r in all_diag_runs),
        "draft_acc": sum(r["tokens"]["draft_acc"] for r in all_diag_runs),
        "prefill_slot_h": sum(r["tokens"]["prefill_slot_h"] for r in all_diag_runs),
        "decode_slot_h": sum(r["tokens"]["decode_slot_h"] for r in all_diag_runs),
    }
    totals["cache_hit_pct"] = 100.0 * totals["cached_tokens"] / max(1, totals["prompt_tokens"])
    totals["mtp_acc_pct"] = 100.0 * totals["draft_acc"] / max(1, totals["draft_n"])

    summary = {
        "totals": totals,
        "control_a_empty_rag": ctrl_a,
        "control_b_rag_check": ctrl_b,
        "control_c_turn_cap_100": ctrl_c,
        "runs": diag,
        "anchors": anchors,
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2) + "\n")

    def fmt_ci(ci: list[float]) -> str:
        return f"{ci[0]:+.3f} [{ci[1]:+.3f}, {ci[2]:+.3f}]"

    print(f"=== PR 3 DIAGNOSTICS COMPLETE ({totals['runs']} runs, {totals['attempts']} att, {totals['infra_errors']} infra err, {totals['total_tokens']/1e6:.2f}M tok) ===")
    print("\n--- Control A: Empty-RAG (Held-out) ---")
    for m in MODELS:
        x = ctrl_a["per_model"][m]
        print(f"  {m:12s} | Prompt={x['prompt'][0]:.3f} Empty={x['empty_rag'][0]:.3f} RAG={x['rag'][0]:.3f} | Empty-Prompt={fmt_ci(x['empty_minus_prompt'])} | RAG-Empty={fmt_ci(x['rag_minus_empty'])} | search_docs(empty/rag)={x['search_docs_att_empty']}/{x['search_docs_att_rag']}")
    xm = ctrl_a["four_model_mean"]
    print(f"  {'4-Model Mean':12s} | Prompt={xm['prompt'][0]:.3f} Empty={xm['empty_rag'][0]:.3f} RAG={xm['rag'][0]:.3f} | Empty-Prompt={fmt_ci(xm['empty_minus_prompt'])} | RAG-Empty={fmt_ci(xm['rag_minus_empty'])} | RAG-Prompt={fmt_ci(xm['rag_minus_prompt'])}")

    print("\n--- Control B: Skill-Free Harness (rag-check) ---")
    for m in MODELS:
        x = ctrl_b["per_model"][m]
        print(f"  {m:12s} | RAG={x['rag'][0]:.3f} Harness={x['harness'][0]:.3f} RAG+check={x['rag_check'][0]:.3f} | RC-RAG={fmt_ci(x['rag_check_minus_rag'])} | RC-Harness={fmt_ci(x['rag_check_minus_harness'])} | RC-Prompt={fmt_ci(x['rag_check_minus_prompt'])}")
    xm = ctrl_b["four_model_mean"]
    print(f"  {'4-Model Mean':12s} | RAG={xm['rag'][0]:.3f} Harness={xm['harness'][0]:.3f} RAG+check={xm['rag_check'][0]:.3f} | RC-RAG={fmt_ci(xm['rag_check_minus_rag'])} | RC-Harness={fmt_ci(xm['rag_check_minus_harness'])} | RC-Prompt={fmt_ci(xm['rag_check_minus_prompt'])} | RC-Base={fmt_ci(xm['rag_check_minus_baseline'])}")

    print("\n--- Control C: Turn Cap 100 ---")
    for k, x in ctrl_c.items():
        print(f"  {k:18s} | 50t={x['cap_50'][0]:.3f} -> 100t={x['cap_100'][0]:.3f} | Δ={fmt_ci(x['delta_100_minus_50'])} | full_Δ={fmt_ci(x['full_delta_100_minus_50'])} | solved>50t={x['solved_gt50_turns']} | turns={x['turns_50_vs_100'][0]:.1f}->{x['turns_50_vs_100'][1]:.1f}")


if __name__ == "__main__":
    main()
