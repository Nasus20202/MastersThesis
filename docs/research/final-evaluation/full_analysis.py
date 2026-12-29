#!/usr/bin/env python3
"""Complete reproducible analysis for the final 52-run evaluation (#30/#31).

Reads all 52 verified runs from docs/research/final-evaluation/raw/ and computes:
  - Integrity verification (4,168 attempts across 24 Held-out + 24 Dev + 4 Empty-RAG)
  - Single-condition 95% bootstrap CIs (macro score, full-repair rate) per D-049/D-074
  - Paired per-scenario 95% bootstrap CIs for RQ1 (macro), RQ2 (full), RQ4 (tokens/calls/time)
  - Direct paired difference-of-differences 95% CIs for all D-074 star (★) ranking claims
  - 24-run Held-out variance decomposition & inconclusive-comparison audit (R=5 vs R=∞)
  - Empty-RAG 3-way decomposition (prompt -> empty-rag -> full rag)
  - Dev vs Held-out generalization gap across all 5 adaptation methods
  - GPU throughput (prefill, decode/slot, aggregate, MTP acceptance) and cost ledger

Saves structured JSON to docs/research/final-evaluation/analysis_summary.json.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = next(p for p in Path(__file__).resolve().parents if (p / ".git").exists())
RAW_ROOT = REPO_ROOT / "docs" / "research" / "final-evaluation" / "raw"
STATE_FILE = REPO_ROOT / "benchmark" / "results" / "final-run-state.json"
OUT_JSON = REPO_ROOT / "docs" / "research" / "final-evaluation" / "analysis_summary.json"

MODELS = ["gemma-4-e2b", "gemma-4-e4b", "qwen35-4b", "qwen35-9b"]
MODEL_DISPLAY = {
    "gemma-4-e2b": "Gemma 4 E2B",
    "gemma-4-e4b": "Gemma 4 E4B",
    "qwen35-4b": "Qwen3.5 4B",
    "qwen35-9b": "Qwen3.5 9B",
}
CORE_CONDS = ["baseline", "prompt", "skill", "rag", "harness", "fine-tuning"]
DEV_CONDS = CORE_CONDS + ["empty-rag"]

PREDICTIONS: list[tuple[str, str, str, dict[str, str], str]] = [
    ("Prompt − baseline", "prompt", "baseline", {
        "gemma-4-e2b": "Clear gain", "gemma-4-e4b": "Clear gain",
        "qwen35-4b": "Small gain", "qwen35-9b": "Small gain",
    }, "Clear gain"),
    ("Skill − baseline", "skill", "baseline", {
        "gemma-4-e2b": "Clear gain", "gemma-4-e4b": "Clear gain",
        "qwen35-4b": "Small gain", "qwen35-9b": "Small gain",
    }, "Clear gain"),
    ("RAG − baseline", "rag", "baseline", {
        "gemma-4-e2b": "Clear gain", "gemma-4-e4b": "Clear gain",
        "qwen35-4b": "Small gain", "qwen35-9b": "Small gain",
    }, "Clear gain"),
    ("Harness − baseline", "harness", "baseline", {
        "gemma-4-e2b": "Clear gain", "gemma-4-e4b": "Strong gain (separated)",
        "qwen35-4b": "Small gain", "qwen35-9b": "Small gain",
    }, "Clear gain"),
    ("Fine-tuning − baseline", "fine-tuning", "baseline", {
        "gemma-4-e2b": "Strong gain (separated)", "gemma-4-e4b": "Strong gain (separated)",
        "qwen35-4b": "Small gain", "qwen35-9b": "Small gain",
    }, "Clear gain"),
    ("Skill − prompt", "skill", "prompt", {
        "gemma-4-e2b": "Little change", "gemma-4-e4b": "Little change",
        "qwen35-4b": "Little change", "qwen35-9b": "Little change",
    }, "Little change"),
    ("RAG − prompt", "rag", "prompt", {
        "gemma-4-e2b": "Little change", "gemma-4-e4b": "Little change",
        "qwen35-4b": "Little change", "qwen35-9b": "Little change",
    }, "Little change"),
    ("Harness − skill", "harness", "skill", {
        "gemma-4-e2b": "Little change", "gemma-4-e4b": "Clear gain",
        "qwen35-4b": "Little change", "qwen35-9b": "Little change",
    }, "Small gain"),
    ("Harness − RAG", "harness", "rag", {
        "gemma-4-e2b": "Little change", "gemma-4-e4b": "Clear gain",
        "qwen35-4b": "Little change", "qwen35-9b": "Little change",
    }, "Small gain"),
    ("Fine-tuning − prompt", "fine-tuning", "prompt", {
        "gemma-4-e2b": "Clear gain", "gemma-4-e4b": "Clear gain",
        "qwen35-4b": "Small gain", "qwen35-9b": "Small gain",
    }, "Clear gain"),
    ("Skill − RAG", "skill", "rag", {
        "gemma-4-e2b": "Open", "gemma-4-e4b": "Open",
        "qwen35-4b": "Open", "qwen35-9b": "Open",
    }, "Open"),
]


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
        return [float(arr.mean()), float(means[int(0.025 * n_resamples)]), float(means[int(0.975 * n_resamples)])]
    except ImportError:
        mean = sum(vals) / k
        rng = random.Random(seed)
        samples = sorted(sum(vals[rng.randrange(k)] for _ in range(k)) / k for _ in range(n_resamples))
        return [mean, samples[int(0.025 * n_resamples)], samples[int(0.975 * n_resamples)]]


def parse_iso(ts: str) -> dt.datetime:
    ts = ts.replace("Z", "+00:00")
    if "." in ts:
        head, tail = ts.split(".", 1)
        for sep in ("+", "-"):
            if sep in tail:
                frac, tz = tail.split(sep, 1)
                ts = f"{head}.{frac[:6]}{sep}{tz}"
                break
    return dt.datetime.fromisoformat(ts)


def load_state_index() -> dict[tuple[str, str, str], dict[str, Any]]:
    if not STATE_FILE.exists():
        return {}
    st = json.loads(STATE_FILE.read_text())
    out: dict[tuple[str, str, str], dict[str, Any]] = {}
    for rec in st.get("runs", []):
        if rec.get("status") == "success" and rec.get("verified"):
            out[(rec["phase"], rec["model"], rec["condition"])] = rec
    return out


def judge_prediction(expected: str, ci: list[float], new_single_ci: list[float], old_single_ci: list[float]) -> str:
    _, lo, hi = ci
    if expected == "Open":
        return "Descriptive"
    if expected == "Little change":
        if lo > 0 or hi < 0:
            return "Contradicted"
        return "Unresolved (expected)"
    if expected == "Strong gain (separated)":
        if hi < 0:
            return "Contradicted"
        if lo > 0:
            if new_single_ci[1] > old_single_ci[2]:
                return "Fully supported"
            return "Partially supported (paired)"
        return "Unresolved"
    # Clear gain / Small gain
    if lo > 0:
        return "Supported"
    if hi < 0:
        return "Contradicted"
    return "Unresolved"


def load_run(phase: str, model: str, cond: str, state_rec: dict[str, Any] | None) -> dict[str, Any]:
    cdir = RAW_ROOT / phase / model / cond
    run_dirs = sorted(p for p in cdir.glob("run-*") if p.is_dir())
    assert run_dirs, f"Missing run-* under {cdir}"
    rdir = run_dirs[-1]
    run_meta = json.loads((rdir / "run.json").read_text())
    srv_path = cdir / "server-vast.json"
    srv = json.loads(srv_path.read_text()) if srv_path.exists() else {}
    inst = srv.get("instance", {})

    att_files = [
        p for p in sorted(rdir.rglob("*.json"))
        if p.name not in ("run.json", "results.json") and "summary" not in p.name
    ]
    atts = []
    for f in att_files:
        d = json.loads(f.read_text())
        if "grading" in d and "scenario_id" in d:
            atts.append(d)

    expected_n = 120 if phase == "held-out" else 46
    assert len(atts) == expected_n, f"{phase}/{model}/{cond}: expected {expected_n}, got {len(atts)}"

    by_sc: dict[str, list[dict[str, Any]]] = defaultdict(list)
    terms: Counter[str] = Counter()
    infra_errs = 0
    timeout_errs = 0
    benign_teardown_errs = 0
    prompt_n = pred_n = draft_n = draft_acc = 0
    prompt_ms = pred_ms = 0.0
    search_calls_total = 0
    attempts_with_search = 0

    for a in atts:
        by_sc[a["scenario_id"]].append(a)
        ag = a.get("agent") or {}
        term = ag.get("termination") or "unknown"
        terms[term] += 1
        err = a.get("error") or ""
        if err:
            if term == "timeout":
                timeout_errs += 1
            elif "stop sandbox" in err or "delete cluster" in err:
                benign_teardown_errs += 1
            else:
                infra_errs += 1
        # search_docs calls
        tc_list = ag.get("tool_calls") or []
        scalls = sum(1 for tc in tc_list if (tc.get("name") or (tc.get("function") or {}).get("name")) == "search_docs")
        if scalls == 0:
            for m in ag.get("messages") or []:
                for tc in m.get("tool_calls") or []:
                    nm = tc.get("name") or (tc.get("function") or {}).get("name")
                    if nm == "search_docs":
                        scalls += 1
        search_calls_total += scalls
        if scalls > 0:
            attempts_with_search += 1
        for item in ag.get("responses") or []:
            tm = (item.get("response") or {}).get("timings") or {}
            if tm:
                prompt_n += int(tm.get("prompt_n") or 0)
                prompt_ms += float(tm.get("prompt_ms") or 0.0)
                pred_n += int(tm.get("predicted_n") or 0)
                pred_ms += float(tm.get("predicted_ms") or 0.0)
                draft_n += int(tm.get("draft_n") or 0)
                draft_acc += int(tm.get("draft_n_accepted") or 0)

    sids = sorted(by_sc.keys())
    sc_scores = {s: [a["grading"]["score"] for a in by_sc[s]] for s in sids}
    sc_means = [sum(sc_scores[s]) / len(sc_scores[s]) for s in sids]
    sc_fulls = [sum(1 for x in sc_scores[s] if x == 1.0) / len(sc_scores[s]) for s in sids]
    sc_parts = [sum(1 for x in sc_scores[s] if 0.0 < x < 1.0) / len(sc_scores[s]) for s in sids]
    sc_zeros = [sum(1 for x in sc_scores[s] if x == 0.0) / len(sc_scores[s]) for s in sids]
    def _ncalls(a):
        ag = a.get("agent") or {}
        if ag.get("tool_call_count") is not None:
            return int(ag["tool_call_count"])
        tc = ag.get("tool_calls", 0)
        return len(tc) if isinstance(tc, list) else int(tc or 0)

    def _ntoks(a):
        ag = a.get("agent") or {}
        tu = ag.get("token_usage") or {}
        if tu.get("total_tokens"):
            return int(tu["total_tokens"])
        return int((a.get("usage") or {}).get("total_tokens", 0))

    def _ndur(a):
        ag = a.get("agent") or {}
        return float(ag.get("duration_seconds") or a.get("duration_seconds") or 0.0)

    sc_turns = [sum((a.get("agent") or {}).get("turns", 0) for a in by_sc[s]) / len(by_sc[s]) for s in sids]
    sc_calls = [sum(_ncalls(a) for a in by_sc[s]) / len(by_sc[s]) for s in sids]
    sc_toks = [sum(_ntoks(a) for a in by_sc[s]) / len(by_sc[s]) for s in sids]
    sc_durs = [sum(_ndur(a) for a in by_sc[s]) / len(by_sc[s]) for s in sids]

    n_full = sum(1 for a in atts if a["grading"]["score"] == 1.0)
    n_part = sum(1 for a in atts if 0.0 < a["grading"]["score"] < 1.0)
    n_zero = sum(1 for a in atts if a["grading"]["score"] == 0.0)

    c_all = sum(1 for s in sids if all(x == 1.0 for x in sc_scores[s]))
    c_none = sum(1 for s in sids if all(x < 1.0 for x in sc_scores[s]))
    c_some = len(sids) - c_all - c_none

    t0 = parse_iso(run_meta["started_at"])
    t1 = parse_iso(run_meta["completed_at"])
    bench_min = max(0.01, (t1 - t0).total_seconds() / 60.0)
    gh_min = float(state_rec["elapsed_min"]) if state_rec and state_rec.get("elapsed_min") else bench_min
    dph = float(inst.get("dph_total") or (state_rec or {}).get("dph_total") or 0.0)
    cost_usd = dph * (gh_min / 60.0) if dph else 0.0

    # Also compute per-attempt inference time from usage/agent timings if available
    prefill_tps = (prompt_n / (prompt_ms / 1000.0)) if prompt_ms > 0 else 0.0
    decode_tps = (pred_n / (pred_ms / 1000.0)) if pred_ms > 0 else 0.0
    agg_tps = (pred_n / (bench_min * 60.0)) if pred_n > 0 else 0.0
    mtp_acc = (draft_acc / draft_n) if draft_n > 0 else 0.0

    return {
        "phase": phase,
        "model": model,
        "condition": cond,
        "run_dir": rdir.name,
        "run_id": (state_rec or {}).get("run_id") or rdir.name,
        "instance_id": inst.get("id") or (state_rec or {}).get("instance_id"),
        "gpu_geo": inst.get("geolocation") or (state_rec or {}).get("gpu_geo") or "",
        "dph_total": dph,
        "bench_min": round(bench_min, 2),
        "wall_min": round(gh_min, 2),
        "cost_usd": round(cost_usd, 4),
        "n_attempts": len(atts),
        "n_scenarios": len(sids),
        "sids": sids,
        "sc_scores": sc_scores,
        "sc_means": sc_means,
        "sc_fulls": sc_fulls,
        "sc_turns": sc_turns,
        "sc_calls": sc_calls,
        "sc_toks": sc_toks,
        "sc_durs": sc_durs,
        "macro_ci": boot_ci(sc_means),
        "full_ci": boot_ci(sc_fulls),
        "n_full": n_full,
        "n_part": n_part,
        "n_zero": n_zero,
        "part_rate": sum(sc_parts) / len(sc_parts),
        "zero_rate": sum(sc_zeros) / len(sc_zeros),
        "c_all": c_all,
        "c_some": c_some,
        "c_none": c_none,
        "mean_turns": sum(sc_turns) / len(sc_turns),
        "mean_calls": sum(sc_calls) / len(sc_calls),
        "mean_tokens": sum(sc_toks) / len(sc_toks),
        "mean_duration_s": sum(sc_durs) / len(sc_durs),
        "terminations": dict(terms),
        "infra_errors": infra_errs,
        "timeout_errors": timeout_errs,
        "benign_teardown_errors": benign_teardown_errs,
        "search_calls_per_attempt": search_calls_total / len(atts),
        "attempts_with_search_pct": attempts_with_search / len(atts),
        "prefill_tps": round(prefill_tps, 1),
        "decode_tps_slot": round(decode_tps, 1),
        "agg_decode_tps": round(agg_tps, 1),
        "mtp_acc": round(mtp_acc, 4),
        "note": (state_rec or {}).get("note") or "",
    }


def inspect_timings_from_live_report(phase: str, model: str, cond: str) -> dict[str, Any]:
    """Use exact timing extraction logic from live_report.py (reads attempt.agent.inference_calls)."""
    cdir = RAW_ROOT / phase / model / cond
    rdir = sorted(p for p in cdir.glob("run-*") if p.is_dir())[-1]
    run_meta = json.loads((rdir / "run.json").read_text())
    t0 = parse_iso(run_meta["started_at"])
    t1 = parse_iso(run_meta["completed_at"])
    bench_s = max(1.0, (t1 - t0).total_seconds())
    prompt_n = pred_n = draft_n = draft_acc = 0
    prompt_ms = pred_ms = 0.0
    inf_s_per_att = []
    for p in sorted(rdir.rglob("*.json")):
        if p.name in ("run.json", "results.json") or "summary" in p.name:
            continue
        d = json.loads(p.read_text())
        if "grading" not in d:
            continue
        ag = d.get("agent") or {}
        att_inf_ms = 0.0
        for item in ag.get("responses") or []:
            tm = (item.get("response") or {}).get("timings") or {}
            if not tm:
                continue
            pn = int(tm.get("prompt_n") or 0)
            pm = float(tm.get("prompt_ms") or 0.0)
            prn = int(tm.get("predicted_n") or 0)
            prm = float(tm.get("predicted_ms") or 0.0)
            prompt_n += pn; prompt_ms += pm
            pred_n += prn; pred_ms += prm
            draft_n += int(tm.get("draft_n") or 0)
            draft_acc += int(tm.get("draft_n_accepted") or 0)
            att_inf_ms += pm + prm
        inf_s_per_att.append(att_inf_ms / 1000.0)
    return {
        "prefill_tps": round(prompt_n / (prompt_ms / 1000.0), 1) if prompt_ms > 0 else 0.0,
        "decode_tps_slot": round(pred_n / (pred_ms / 1000.0), 1) if pred_ms > 0 else 0.0,
        "agg_decode_tps": round(pred_n / bench_s, 1) if pred_n > 0 else 0.0,
        "mtp_acc": round(draft_acc / draft_n, 4) if draft_n > 0 else 0.0,
        "mean_inference_s": round(sum(inf_s_per_att) / max(1, len(inf_s_per_att)), 1),
    }


def variance_decomp(runs_by_key: dict[tuple[str, str], dict[str, Any]], cond_a: str, cond_b: str, models: list[str]) -> dict[str, Any]:
    """Random-effects / ANOVA variance decomposition of paired scenario means (R=5 repeats).

    For each scenario i (i=1..24):
      d_i = mean_m (mean_r score_{m,a,i,r} - mean_r score_{m,b,i,r})
    Within-scenario repeat variance of d_i (treating repeats as independent draws per model/cond):
      v_within_i = (1 / |M|^2) * sum_m (s^2_{m,a,i}/R + s^2_{m,b,i}/R)
    Total observed variance of d_i across S=24 scenarios:
      S^2_obs = sample_var(d_1..d_24)
    Mean within-scenario repeat noise contribution:
      V_within = mean_i(v_within_i)
    Estimated true between-scenario heterogeneity:
      tau^2 = max(0, S^2_obs - V_within)
    Standard error at R=5: SE_5 = sqrt(S^2_obs / 24)
    Standard error floor at R=inf: SE_inf = sqrt(tau^2 / 24)
    """
    sids = runs_by_key[(models[0], cond_a)]["sids"]
    S = len(sids)
    R = 5
    M = len(models)
    d_list = []
    v_within_list = []
    for s in sids:
        dm = 0.0
        vw = 0.0
        for m in models:
            xa = runs_by_key[(m, cond_a)]["sc_scores"][s]
            xb = runs_by_key[(m, cond_b)]["sc_scores"][s]
            ma = sum(xa) / len(xa)
            mb = sum(xb) / len(xb)
            dm += (ma - mb) / M
            va = sum((x - ma) ** 2 for x in xa) / (len(xa) - 1)
            vb = sum((x - mb) ** 2 for x in xb) / (len(xb) - 1)
            vw += (va / len(xa) + vb / len(xb)) / (M * M)
        d_list.append(dm)
        v_within_list.append(vw)
    mean_d = sum(d_list) / S
    s2_obs = sum((x - mean_d) ** 2 for x in d_list) / (S - 1)
    v_within = sum(v_within_list) / S
    tau2 = max(0.0, s2_obs - v_within)
    se_5 = math.sqrt(s2_obs / S)
    se_inf = math.sqrt(tau2 / S)
    share_within = (v_within / s2_obs) if s2_obs > 0 else 0.0
    ci_boot = boot_ci(d_list)
    ci_inf = [mean_d, mean_d - 1.96 * se_inf, mean_d + 1.96 * se_inf]
    resolved_at_5 = (ci_boot[1] > 0) or (ci_boot[2] < 0)
    resolvable_at_inf = (ci_inf[1] > 0) or (ci_inf[2] < 0)
    # If resolvable at inf, approximate R needed so 1.96 * sqrt((tau^2 + (5*v_within)/R)/24) < |mean_d|
    r_needed = None
    if not resolved_at_5 and resolvable_at_inf and abs(mean_d) > 1e-9:
        target_var = (abs(mean_d) / 1.96) ** 2 * S
        rem = target_var - tau2
        if rem > 0 and v_within > 0:
            r_needed = math.ceil((5.0 * v_within) / rem)
    return {
        "mean_delta": round(mean_d, 4),
        "ci_r5": [round(x, 4) for x in ci_boot],
        "ci_r_inf_normal": [round(x, 4) for x in ci_inf],
        "se_r5": round(se_5, 4),
        "se_r_inf": round(se_inf, 4),
        "within_repeat_var_share": round(min(1.0, share_within), 3),
        "between_scenario_var_share": round(max(0.0, 1.0 - share_within), 3),
        "resolved_at_5": resolved_at_5,
        "resolvable_at_inf": resolvable_at_inf,
        "est_repeats_needed": r_needed,
    }


def main() -> None:
    state_idx = load_state_index()
    runs: dict[tuple[str, str, str], dict[str, Any]] = {}

    for m in MODELS:
        for c in CORE_CONDS:
            r = load_run("held-out", m, c, state_idx.get(("held-out", m, c)))
            r.update(inspect_timings_from_live_report("held-out", m, c))
            runs[("held-out", m, c)] = r
        for c in DEV_CONDS:
            r = load_run("development", m, c, state_idx.get(("development", m, c)))
            r.update(inspect_timings_from_live_report("development", m, c))
            runs[("development", m, c)] = r

    # Verify totals
    total_runs = len(runs)
    total_attempts = sum(r["n_attempts"] for r in runs.values())
    total_infra = sum(r["infra_errors"] for r in runs.values())
    assert total_runs == 52 and total_attempts == 4168 and total_infra == 0, (
        f"Integrity failure: runs={total_runs} att={total_attempts} infra={total_infra}"
    )

    ho = {(m, c): runs[("held-out", m, c)] for m in MODELS for c in CORE_CONDS}
    dv = {(m, c): runs[("development", m, c)] for m in MODELS for c in DEV_CONDS}

    # 4-model means for Held-out and Dev
    ho_means = {}
    for c in CORE_CONDS:
        sids = ho[(MODELS[0], c)]["sids"]
        m_sc = [sum(ho[(m, c)]["sc_means"][i] for m in MODELS) / 4 for i in range(len(sids))]
        f_sc = [sum(ho[(m, c)]["sc_fulls"][i] for m in MODELS) / 4 for i in range(len(sids))]
        t_sc = [sum(ho[(m, c)]["sc_toks"][i] for m in MODELS) / 4 for i in range(len(sids))]
        k_sc = [sum(ho[(m, c)]["sc_calls"][i] for m in MODELS) / 4 for i in range(len(sids))]
        ho_means[c] = {
            "macro_ci": boot_ci(m_sc),
            "full_ci": boot_ci(f_sc),
            "n_full": sum(ho[(m, c)]["n_full"] for m in MODELS),
            "n_part": sum(ho[(m, c)]["n_part"] for m in MODELS),
            "n_zero": sum(ho[(m, c)]["n_zero"] for m in MODELS),
            "c_all": sum(ho[(m, c)]["c_all"] for m in MODELS),
            "c_some": sum(ho[(m, c)]["c_some"] for m in MODELS),
            "c_none": sum(ho[(m, c)]["c_none"] for m in MODELS),
            "mean_turns": sum(ho[(m, c)]["mean_turns"] for m in MODELS) / 4,
            "mean_calls": sum(k_sc) / len(k_sc),
            "mean_tokens": sum(t_sc) / len(t_sc),
            "mean_inference_s": sum(ho[(m, c)]["mean_inference_s"] for m in MODELS) / 4,
            "direct_cost_usd": round(sum(ho[(m, c)]["cost_usd"] for m in MODELS), 4),
        }

    dv_means = {}
    for c in DEV_CONDS:
        sids = dv[(MODELS[0], c)]["sids"]
        m_sc = [sum(dv[(m, c)]["sc_means"][i] for m in MODELS) / 4 for i in range(len(sids))]
        f_sc = [sum(dv[(m, c)]["sc_fulls"][i] for m in MODELS) / 4 for i in range(len(sids))]
        dv_means[c] = {
            "macro_ci": boot_ci(m_sc),
            "full_ci": boot_ci(f_sc),
            "n_full": sum(dv[(m, c)]["n_full"] for m in MODELS),
            "mean_turns": sum(dv[(m, c)]["mean_turns"] for m in MODELS) / 4,
            "mean_calls": sum(dv[(m, c)]["mean_calls"] for m in MODELS) / 4,
            "mean_tokens": sum(dv[(m, c)]["mean_tokens"] for m in MODELS) / 4,
            "direct_cost_usd": round(sum(dv[(m, c)]["cost_usd"] for m in MODELS), 4),
        }

    # Paired comparisons for Held-out (RQ1 macro, RQ2 full, RQ4 tokens/calls) & Dev
    def paired_table(src, cond_means, phase_name):
        out = []
        for name, a, b, pm_exp, mean_exp in PREDICTIONS:
            row = {"comparison": name, "a": a, "b": b, "per_model": {}, "mean": {}}
            for m in MODELS:
                dm = [src[(m, a)]["sc_means"][i] - src[(m, b)]["sc_means"][i] for i in range(len(src[(m, a)]["sids"]))]
                df = [src[(m, a)]["sc_fulls"][i] - src[(m, b)]["sc_fulls"][i] for i in range(len(src[(m, a)]["sids"]))]
                dtok = [src[(m, a)]["sc_toks"][i] - src[(m, b)]["sc_toks"][i] for i in range(len(src[(m, a)]["sids"]))]
                dcal = [src[(m, a)]["sc_calls"][i] - src[(m, b)]["sc_calls"][i] for i in range(len(src[(m, a)]["sids"]))]
                ci_m = boot_ci(dm)
                row["per_model"][m] = {
                    "macro_ci": ci_m,
                    "full_ci": boot_ci(df),
                    "tokens_ci": boot_ci(dtok),
                    "calls_ci": boot_ci(dcal),
                    "expected": pm_exp[m],
                    "verdict": judge_prediction(pm_exp[m], ci_m, src[(m, a)]["macro_ci"], src[(m, b)]["macro_ci"]),
                }
            # 4-model mean paired diffs
            n_sc = len(src[(MODELS[0], a)]["sids"])
            dm_all = [sum(src[(m, a)]["sc_means"][i] - src[(m, b)]["sc_means"][i] for m in MODELS) / 4 for i in range(n_sc)]
            df_all = [sum(src[(m, a)]["sc_fulls"][i] - src[(m, b)]["sc_fulls"][i] for m in MODELS) / 4 for i in range(n_sc)]
            dtok_all = [sum(src[(m, a)]["sc_toks"][i] - src[(m, b)]["sc_toks"][i] for m in MODELS) / 4 for i in range(n_sc)]
            dcal_all = [sum(src[(m, a)]["sc_calls"][i] - src[(m, b)]["sc_calls"][i] for m in MODELS) / 4 for i in range(n_sc)]
            ci_all = boot_ci(dm_all)
            row["mean"] = {
                "macro_ci": ci_all,
                "full_ci": boot_ci(df_all),
                "tokens_ci": boot_ci(dtok_all),
                "calls_ci": boot_ci(dcal_all),
                "expected": mean_exp,
                "verdict": judge_prediction(mean_exp, ci_all, cond_means[a]["macro_ci"], cond_means[b]["macro_ci"]),
            }
            out.append(row)
        return out

    ho_paired = paired_table(ho, ho_means, "held-out")
    dv_paired = paired_table(dv, dv_means, "development")

    # D-074 ★ direct paired difference-of-differences ranking claims (Held-out)
    def diff_of_diffs(fn):
        vals = [fn(i) for i in range(24)]
        return boot_ci(vals)

    star_claims = {
        "Prompt-base vs RAG-prompt (4-model mean)": diff_of_diffs(
            lambda i: sum((ho[(m, "prompt")]["sc_means"][i] - ho[(m, "baseline")]["sc_means"][i]) - (ho[(m, "rag")]["sc_means"][i] - ho[(m, "prompt")]["sc_means"][i]) for m in MODELS) / 4
        ),
        "Prompt-base vs FT-prompt (4-model mean)": diff_of_diffs(
            lambda i: sum((ho[(m, "prompt")]["sc_means"][i] - ho[(m, "baseline")]["sc_means"][i]) - (ho[(m, "fine-tuning")]["sc_means"][i] - ho[(m, "prompt")]["sc_means"][i]) for m in MODELS) / 4
        ),
        "Prompt-base vs Harness-skill (4-model mean)": diff_of_diffs(
            lambda i: sum((ho[(m, "prompt")]["sc_means"][i] - ho[(m, "baseline")]["sc_means"][i]) - (ho[(m, "harness")]["sc_means"][i] - ho[(m, "skill")]["sc_means"][i]) for m in MODELS) / 4
        ),
        "FT-prompt: E2B vs E4B (macro)": diff_of_diffs(
            lambda i: (ho[("gemma-4-e2b", "fine-tuning")]["sc_means"][i] - ho[("gemma-4-e2b", "prompt")]["sc_means"][i])
            - (ho[("gemma-4-e4b", "fine-tuning")]["sc_means"][i] - ho[("gemma-4-e4b", "prompt")]["sc_means"][i])
        ),
        "FT-prompt: E2B vs E4B (RQ2 full-repair)": diff_of_diffs(
            lambda i: (ho[("gemma-4-e2b", "fine-tuning")]["sc_fulls"][i] - ho[("gemma-4-e2b", "prompt")]["sc_fulls"][i])
            - (ho[("gemma-4-e4b", "fine-tuning")]["sc_fulls"][i] - ho[("gemma-4-e4b", "prompt")]["sc_fulls"][i])
        ),
        "Harness-baseline: E4B vs E2B": diff_of_diffs(
            lambda i: (ho[("gemma-4-e4b", "harness")]["sc_means"][i] - ho[("gemma-4-e4b", "baseline")]["sc_means"][i])
            - (ho[("gemma-4-e2b", "harness")]["sc_means"][i] - ho[("gemma-4-e2b", "baseline")]["sc_means"][i])
        ),
        "Harness-skill: E4B vs E2B": diff_of_diffs(
            lambda i: (ho[("gemma-4-e4b", "harness")]["sc_means"][i] - ho[("gemma-4-e4b", "skill")]["sc_means"][i])
            - (ho[("gemma-4-e2b", "harness")]["sc_means"][i] - ho[("gemma-4-e2b", "skill")]["sc_means"][i])
        ),
        "Harness-RAG: E4B vs E2B": diff_of_diffs(
            lambda i: (ho[("gemma-4-e4b", "harness")]["sc_means"][i] - ho[("gemma-4-e4b", "rag")]["sc_means"][i])
            - (ho[("gemma-4-e2b", "harness")]["sc_means"][i] - ho[("gemma-4-e2b", "rag")]["sc_means"][i])
        ),
        "FT-baseline vs Harness-baseline (E2B)": diff_of_diffs(
            lambda i: (ho[("gemma-4-e2b", "fine-tuning")]["sc_means"][i] - ho[("gemma-4-e2b", "baseline")]["sc_means"][i])
            - (ho[("gemma-4-e2b", "harness")]["sc_means"][i] - ho[("gemma-4-e2b", "baseline")]["sc_means"][i])
        ),
        "RAG-baseline vs Harness-baseline (4-model mean)": diff_of_diffs(
            lambda i: sum((ho[(m, "rag")]["sc_means"][i] - ho[(m, "harness")]["sc_means"][i]) for m in MODELS) / 4
        ),
        "RAG-baseline vs FT-baseline (4-model mean)": diff_of_diffs(
            lambda i: sum((ho[(m, "rag")]["sc_means"][i] - ho[(m, "fine-tuning")]["sc_means"][i]) for m in MODELS) / 4
        ),
    }

    # Empty-RAG 3-way decomposition on Dev
    empty_decomp = {}
    for m in MODELS:
        n_sc = len(dv[(m, "rag")]["sids"])
        e_p = [dv[(m, "empty-rag")]["sc_means"][i] - dv[(m, "prompt")]["sc_means"][i] for i in range(n_sc)]
        r_e = [dv[(m, "rag")]["sc_means"][i] - dv[(m, "empty-rag")]["sc_means"][i] for i in range(n_sc)]
        r_p = [dv[(m, "rag")]["sc_means"][i] - dv[(m, "prompt")]["sc_means"][i] for i in range(n_sc)]
        empty_decomp[m] = {
            "prompt": dv[(m, "prompt")]["macro_ci"],
            "empty_rag": dv[(m, "empty-rag")]["macro_ci"],
            "rag": dv[(m, "rag")]["macro_ci"],
            "empty_minus_prompt": boot_ci(e_p),
            "rag_minus_empty": boot_ci(r_e),
            "rag_minus_prompt": boot_ci(r_p),
        }
    n_sc = len(dv[(MODELS[0], "rag")]["sids"])
    empty_decomp["mean"] = {
        "prompt": dv_means["prompt"]["macro_ci"],
        "empty_rag": dv_means["empty-rag"]["macro_ci"],
        "rag": dv_means["rag"]["macro_ci"],
        "empty_minus_prompt": boot_ci([sum(dv[(m, "empty-rag")]["sc_means"][i] - dv[(m, "prompt")]["sc_means"][i] for m in MODELS) / 4 for i in range(n_sc)]),
        "rag_minus_empty": boot_ci([sum(dv[(m, "rag")]["sc_means"][i] - dv[(m, "empty-rag")]["sc_means"][i] for m in MODELS) / 4 for i in range(n_sc)]),
        "rag_minus_prompt": boot_ci([sum(dv[(m, "rag")]["sc_means"][i] - dv[(m, "prompt")]["sc_means"][i] for m in MODELS) / 4 for i in range(n_sc)]),
    }

    # 24-run Held-out variance decomposition / inconclusive audit
    var_audit = {"mean": {}, "per_model": {}}
    for name, a, b, _, _ in PREDICTIONS:
        var_audit["mean"][name] = variance_decomp(ho, a, b, MODELS)
        var_audit["per_model"][name] = {m: variance_decomp(ho, a, b, [m]) for m in MODELS}

    # Strip per-scenario raw lists from saved summary JSON (keep it lean & readable)
    compact_runs = {}
    for (ph, m, c), r in runs.items():
        cr = {k: v for k, v in r.items() if k not in ("sids", "sc_scores", "sc_means", "sc_fulls", "sc_turns", "sc_calls", "sc_toks", "sc_durs")}
        compact_runs[f"{ph}/{m}/{c}"] = cr

    payload = {
        "integrity": {
            "total_runs": total_runs,
            "held_out_runs": 24,
            "dev_core_runs": 24,
            "dev_empty_rag_runs": 4,
            "total_attempts": total_attempts,
            "held_out_attempts": 2880,
            "dev_attempts": 1288,
            "infra_errors": total_infra,
            "total_direct_gpu_cost_usd": round(sum(r["cost_usd"] for r in runs.values()), 2),
            "held_out_direct_gpu_cost_usd": round(sum(ho[(m, c)]["cost_usd"] for m in MODELS for c in CORE_CONDS), 2),
            "dev_core_direct_gpu_cost_usd": round(sum(dv[(m, c)]["cost_usd"] for m in MODELS for c in CORE_CONDS), 2),
            "dev_empty_rag_direct_gpu_cost_usd": round(sum(dv[(m, "empty-rag")]["cost_usd"] for m in MODELS), 2),
        },
        "held_out_means": ho_means,
        "dev_means": dv_means,
        "held_out_paired": ho_paired,
        "dev_paired": dv_paired,
        "star_claims": star_claims,
        "empty_rag_decomposition": empty_decomp,
        "variance_audit": var_audit,
        "runs": compact_runs,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n")

    # Print key executive summary tables to stdout
    print("=== INTEGRITY ===")
    print(json.dumps(payload["integrity"], indent=2))
    print("\n=== HELD-OUT 4-MODEL MEANS ===")
    for c in CORE_CONDS:
        hm = ho_means[c]
        print(f"  {c:12s} | macro={hm['macro_ci'][0]:.3f} [{hm['macro_ci'][1]:.3f},{hm['macro_ci'][2]:.3f}] | full={hm['full_ci'][0]*100:5.1f}% [{hm['full_ci'][1]*100:4.1f},{hm['full_ci'][2]*100:4.1f}] | 5/5={hm['c_all']:2d}/96 | turns={hm['mean_turns']:4.1f} calls={hm['mean_calls']:4.1f} tok={hm['mean_tokens']/1000:5.1f}K cost=${hm['direct_cost_usd']:.2f}")
    print("\n=== DEV 4-MODEL MEANS ===")
    for c in DEV_CONDS:
        dm = dv_means[c]
        print(f"  {c:12s} | macro={dm['macro_ci'][0]:.3f} [{dm['macro_ci'][1]:.3f},{dm['macro_ci'][2]:.3f}] | full={dm['full_ci'][0]*100:5.1f}% | turns={dm['mean_turns']:4.1f} calls={dm['mean_calls']:4.1f} tok={dm['mean_tokens']/1000:5.1f}K cost=${dm['direct_cost_usd']:.2f}")
    print("\n=== HELD-OUT vs DEV 4-MODEL PAIRED DELTAS ===")
    for hp, dp in zip(ho_paired, dv_paired):
        hm = hp["mean"]["macro_ci"]
        dm = dp["mean"]["macro_ci"]
        hf = hp["mean"]["full_ci"]
        print(f"  {hp['comparison']:22s} | HO={hm[0]:+.3f} [{hm[1]:+.3f},{hm[2]:+.3f}] ({hp['mean']['verdict']}) | HO_full={hf[0]*100:+5.1f}pp | DEV={dm[0]:+.3f} [{dm[1]:+.3f},{dm[2]:+.3f}]")
    print("\n=== D-074 STAR (★) RANKING CLAIMS (PAIRED DIFF-OF-DIFFS, HELD-OUT) ===")
    for k, v in star_claims.items():
        sig = "SIG" if (v[1] > 0 or v[2] < 0) else "unresolved"
        print(f"  {k:48s}: ΔΔ={v[0]:+.3f} [{v[1]:+.3f}, {v[2]:+.3f}] ({sig})")
    print("\n=== EMPTY-RAG DECOMPOSITION (DEV) ===")
    for k in MODELS + ["mean"]:
        ed = empty_decomp[k]
        print(f"  {k:12s} | prompt={ed['prompt'][0]:.3f} empty={ed['empty_rag'][0]:.3f} rag={ed['rag'][0]:.3f} | E-P={ed['empty_minus_prompt'][0]:+.3f} [{ed['empty_minus_prompt'][1]:+.3f},{ed['empty_minus_prompt'][2]:+.3f}] | R-E={ed['rag_minus_empty'][0]:+.3f} [{ed['rag_minus_empty'][1]:+.3f},{ed['rag_minus_empty'][2]:+.3f}]")
    print("\n=== VARIANCE DECOMPOSITION & INCONCLUSIVE AUDIT (4-MODEL MEAN, HELD-OUT) ===")
    for name, va in var_audit["mean"].items():
        print(f"  {name:22s} | Δ={va['mean_delta']:+.3f} CI_5={va['ci_r5'][1:]:} CI_∞={va['ci_r_inf_normal'][1:]:} | within={va['within_repeat_var_share']*100:4.1f}% between={va['between_scenario_var_share']*100:4.1f}% | res5={va['resolved_at_5']} res∞={va['resolvable_at_inf']} R_need={va['est_repeats_needed']}")


if __name__ == "__main__":
    main()
