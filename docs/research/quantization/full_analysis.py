#!/usr/bin/env python3
"""Statistical and throughput analysis for the held-out quantization sweep.

Reads all 11 new quantization runs under docs/research/quantization/raw/ plus
the 4 frozen held-out Q4 prompt anchors under
docs/research/final-evaluation/raw/held-out/*/prompt/ (15 points, 1,800
attempts total) and writes docs/research/quantization/analysis_summary.json.
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import os
import random
import statistics
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
QUANT_DIR = REPO_ROOT / "docs/research/quantization"
QUANT_RAW = QUANT_DIR / "raw"
ANCHOR_RAW = REPO_ROOT / "docs/research/final-evaluation/raw/held-out"
PROFILES_DIR = REPO_ROOT / "benchmark/model-profiles"

SEED = 42
N_BOOT = 10_000

# Verified GGUF file sizes (bytes) from pinned HuggingFace revisions.
VERIFIED_GGUF_BYTES: dict[str, int] = {
    "gemma-4-e2b-qat-q2": 2_186_192_352,
    "gemma-4-e2b": 2_619_970_944,
    "gemma-4-e2b-q8": 5_048_482_208,
    "gemma-4-e4b-qat-q2": 3_219_516_000,
    "gemma-4-e4b-ptq-q2": 3_757_300_736,
    "gemma-4-e4b-ptq-q4": 5_126_127_872,
    "gemma-4-e4b": 4_215_909_696,
    "gemma-4-e4b-q8": 8_192_861_184,
    "qwen35-4b-q2": 2_122_141_696,
    "qwen35-4b": 2_835_127_296,
    "qwen35-4b-q8": 4_610_821_120,
    "qwen35-9b-q2": 4_441_176_576,
    "qwen35-9b-q3": 4_835_171_328,
    "qwen35-9b": 5_869_310_464,
    "qwen35-9b-q8": 9_786_174_464,
}

# Canonical order of all 15 quantization points.
POINTS: list[dict[str, object]] = [
    {"id": "gemma-4-e2b-qat-q2", "family": "gemma-4-e2b", "label": "Gemma 4 E2B", "quant": "QAT-Q2_K_XL", "bits": 2, "method": "QAT", "source": "new"},
    {"id": "gemma-4-e2b",        "family": "gemma-4-e2b", "label": "Gemma 4 E2B", "quant": "QAT-Q4_K_XL", "bits": 4, "method": "QAT", "source": "anchor"},
    {"id": "gemma-4-e2b-q8",     "family": "gemma-4-e2b", "label": "Gemma 4 E2B", "quant": "Q8_0",        "bits": 8, "method": "PTQ", "source": "new"},
    {"id": "gemma-4-e4b-qat-q2", "family": "gemma-4-e4b", "label": "Gemma 4 E4B", "quant": "QAT-Q2_K_XL", "bits": 2, "method": "QAT", "source": "new"},
    {"id": "gemma-4-e4b-ptq-q2", "family": "gemma-4-e4b", "label": "Gemma 4 E4B", "quant": "PTQ-Q2_K_XL", "bits": 2, "method": "PTQ", "source": "new"},
    {"id": "gemma-4-e4b",        "family": "gemma-4-e4b", "label": "Gemma 4 E4B", "quant": "QAT-Q4_K_XL", "bits": 4, "method": "QAT", "source": "anchor"},
    {"id": "gemma-4-e4b-ptq-q4", "family": "gemma-4-e4b", "label": "Gemma 4 E4B", "quant": "PTQ-Q4_K_XL", "bits": 4, "method": "PTQ", "source": "new"},
    {"id": "gemma-4-e4b-q8",     "family": "gemma-4-e4b", "label": "Gemma 4 E4B", "quant": "Q8_0",        "bits": 8, "method": "PTQ", "source": "new"},
    {"id": "qwen35-4b-q2",       "family": "qwen35-4b",   "label": "Qwen3.5 4B",  "quant": "UD-Q2_K_XL",  "bits": 2, "method": "PTQ", "source": "new"},
    {"id": "qwen35-4b",          "family": "qwen35-4b",   "label": "Qwen3.5 4B",  "quant": "Q4_K_M",      "bits": 4, "method": "PTQ", "source": "anchor"},
    {"id": "qwen35-4b-q8",       "family": "qwen35-4b",   "label": "Qwen3.5 4B",  "quant": "Q8_0",        "bits": 8, "method": "PTQ", "source": "new"},
    {"id": "qwen35-9b-q2",       "family": "qwen35-9b",   "label": "Qwen3.5 9B",  "quant": "UD-Q2_K_XL",  "bits": 2, "method": "PTQ", "source": "new"},
    {"id": "qwen35-9b-q3",       "family": "qwen35-9b",   "label": "Qwen3.5 9B",  "quant": "Q3_K_M",      "bits": 3, "method": "PTQ", "source": "new"},
    {"id": "qwen35-9b",          "family": "qwen35-9b",   "label": "Qwen3.5 9B",  "quant": "Q4_K_M",      "bits": 4, "method": "PTQ", "source": "anchor"},
    {"id": "qwen35-9b-q8",       "family": "qwen35-9b",   "label": "Qwen3.5 9B",  "quant": "Q8_0",        "bits": 8, "method": "PTQ", "source": "new"},
]


def read_profile_env(profile: str) -> dict[str, str]:
    env: dict[str, str] = {}
    path = PROFILES_DIR / f"{profile}.env"
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k] = v
    return env


def bootstrap_mean_ci(values: list[float], rng: random.Random) -> list[float]:
    n = len(values)
    mean_val = sum(values) / n
    samples = []
    for _ in range(N_BOOT):
        s = sum(values[rng.randrange(n)] for _ in range(n)) / n
        samples.append(s)
    samples.sort()
    lo = samples[int(0.025 * N_BOOT)]
    hi = samples[int(0.975 * N_BOOT)]
    return [mean_val, lo, hi]


def paired_ci(a_by_s: dict[str, float], b_by_s: dict[str, float], rng: random.Random) -> list[float]:
    scenarios = sorted(set(a_by_s) & set(b_by_s))
    diffs = [a_by_s[s] - b_by_s[s] for s in scenarios]
    return bootstrap_mean_ci(diffs, rng)


def find_run_dir(point: dict[str, object]) -> Path | None:
    pid = str(point["id"])
    if point["source"] == "anchor":
        base = ANCHOR_RAW / pid / "prompt"
    else:
        base = QUANT_RAW / pid
    runs = sorted(base.glob("run-*"))
    return runs[0] if runs else None


def find_server_meta(run_dir: Path) -> dict[str, object]:
    for cand in [run_dir / "server-vast.json", run_dir.parent / "server-vast.json"]:
        if cand.exists():
            return json.loads(cand.read_text())
    return {}


def analyze_run(point: dict[str, object], run_dir: Path, rng: random.Random) -> dict[str, object]:
    pid = str(point["id"])
    env = read_profile_env(pid)
    sv = find_server_meta(run_dir)
    attempt_files = sorted(
        p for p in run_dir.rglob("*.json")
        if p.name not in ("results.json", "run.json", "server-vast.json")
    )

    by_scen_scores: dict[str, list[float]] = {}
    by_scen_full: dict[str, list[float]] = {}
    by_scen_turns: dict[str, list[float]] = {}

    n_full = n_part = n_zero = 0
    infra_err = agent_err = 0
    turns_list: list[int] = []
    calls_list: list[int] = []
    dur_list: list[float] = []
    turns_solved: list[int] = []
    terms = Counter()
    tool_calls = Counter()
    tool_att_used = Counter()

    # Token & timing accumulators
    prompt_tok = cached_tok = new_prefill_tok = gen_tok = 0
    draft_n = draft_acc = 0
    prompt_ms_sum = pred_ms_sum = 0.0
    per_turn_prefill_tps: list[float] = []
    per_turn_decode_tps: list[float] = []
    att_tokens: list[int] = []

    for fp in attempt_files:
        a = json.loads(fp.read_text())
        scen = a["scenario_id"]
        grading = a.get("grading") or {}
        score = float(grading.get("score") or 0.0)
        is_full = 1.0 if math.isclose(score, 1.0, abs_tol=1e-9) else 0.0
        by_scen_scores.setdefault(scen, []).append(score)
        by_scen_full.setdefault(scen, []).append(is_full)

        if is_full == 1.0:
            n_full += 1
        elif score > 0:
            n_part += 1
        else:
            n_zero += 1

        ag = a.get("agent") or {}
        turns = int(ag.get("turns") or 0)
        calls = int(ag.get("tool_call_count") or 0)
        dur = float(ag.get("duration_seconds") or 0.0)
        turns_list.append(turns)
        calls_list.append(calls)
        dur_list.append(dur)
        by_scen_turns.setdefault(scen, []).append(turns)
        if is_full == 1.0:
            turns_solved.append(turns)

        err = a.get("error") or ag.get("error")
        term = ag.get("termination") or ""
        if err:
            if turns == 0:
                infra_err += 1
                terms["infra_error"] += 1
            elif "deadline exceeded" in str(err).lower():
                agent_err += 1
                terms["timeout_1800s"] += 1
            else:
                infra_err += 1
                terms["other_error"] += 1
        else:
            if term == "turn_limit":
                terms["turn_limit_solved" if is_full == 1.0 else "turn_limit_unsolved"] += 1
            else:
                terms["clean_solved" if is_full == 1.0 else "early_stop_unsolved"] += 1

        used_here = set()
        for tc in ag.get("tool_calls") or []:
            call = tc.get("call") or {}
            name = call.get("name") or tc.get("tool") or tc.get("name") or "unknown"
            tool_calls[name] += 1
            used_here.add(name)
        for name in used_here:
            tool_att_used[name] += 1

        tu = ag.get("token_usage") or {}
        att_p = int(tu.get("prompt_tokens") or 0)
        att_c = int(tu.get("completion_tokens") or 0)
        att_tokens.append(att_p + att_c)

        for r in ag.get("responses") or []:
            resp = r.get("response") or {}
            u = resp.get("usage") or {}
            t = resp.get("timings") or {}
            p_u = int(u.get("prompt_tokens") or 0)
            c_u = int(u.get("cached_tokens") or 0)
            if p_u > 0:
                prompt_tok += p_u
                cached_tok += c_u
            if not t:
                continue
            pn = int(t.get("prompt_n") or 0)
            pm = float(t.get("prompt_ms") or 0.0)
            gn = int(t.get("predicted_n") or 0)
            gm = float(t.get("predicted_ms") or 0.0)
            dn = int(t.get("draft_n") or 0)
            da = int(t.get("draft_n_accepted") or 0)

            new_prefill_tok += pn
            if p_u == 0:
                prompt_tok += pn
            gen_tok += gn
            draft_n += dn
            draft_acc += da
            prompt_ms_sum += pm
            pred_ms_sum += gm
            if pn >= 32 and pm > 0:
                per_turn_prefill_tps.append(pn / (pm / 1000.0))
            if gn >= 16 and gm > 0:
                per_turn_decode_tps.append(gn / (gm / 1000.0))

    scenarios = sorted(by_scen_scores)
    per_scen_macro = {s: sum(by_scen_scores[s]) / len(by_scen_scores[s]) for s in scenarios}
    per_scen_full = {s: sum(by_scen_full[s]) / len(by_scen_full[s]) for s in scenarios}
    per_scen_turns = {s: sum(by_scen_turns[s]) / len(by_scen_turns[s]) for s in scenarios}

    c_all = sum(1 for s in scenarios if all(v == 1.0 for v in by_scen_full[s]))
    c_none = sum(1 for s in scenarios if all(v == 0.0 for v in by_scen_full[s]))
    c_some = len(scenarios) - c_all - c_none

    macro_ci = bootstrap_mean_ci([per_scen_macro[s] for s in scenarios], rng)
    full_ci = bootstrap_mean_ci([per_scen_full[s] for s in scenarios], rng)

    total_tok = prompt_tok + gen_tok
    prefill_tps = new_prefill_tok / (prompt_ms_sum / 1000.0) if prompt_ms_sum > 0 else 0.0
    decode_tps = gen_tok / (pred_ms_sum / 1000.0) if pred_ms_sum > 0 else 0.0
    cache_hit_pct = (cached_tok / prompt_tok * 100.0) if prompt_tok > 0 else 0.0
    mtp_acc_pct = (draft_acc / draft_n * 100.0) if draft_n > 0 else 0.0

    per_turn_prefill_tps.sort()
    per_turn_decode_tps.sort()

    def pct(arr: list[float], q: float) -> float:
        return arr[int(q * (len(arr) - 1))] if arr else 0.0

    size_bytes = VERIFIED_GGUF_BYTES[pid]
    build_raw = str(sv.get("build") or "b10964-b29c606e2")
    build_short = build_raw.split("-")[0]

    return {
        "id": pid,
        "family": point["family"],
        "label": point["label"],
        "quant": point["quant"],
        "bits": point["bits"],
        "method": point["method"],
        "source": point["source"],
        "run_dir": str(run_dir.relative_to(REPO_ROOT)),
        "llama_build": build_short,
        "llama_build_full": build_raw,
        "gpu": (sv.get("instance") or {}).get("gpu_name") or "RTX 3090",
        "gguf": {
            "repository": env["LLAMA_MODEL_REPOSITORY"],
            "revision": env["LLAMA_MODEL_REVISION"],
            "file": env["LLAMA_MODEL_FILE"],
            "sha256": env["LLAMA_MODEL_SHA256"],
            "size_bytes": size_bytes,
            "size_gib": round(size_bytes / (1024**3), 3),
            "size_gb": round(size_bytes / 1e9, 3),
        },
        "attempts": len(attempt_files),
        "infra_errors": infra_err,
        "agent_errors": agent_err,
        "macro_ci": macro_ci,
        "full_ci": full_ci,
        "n_full": n_full,
        "n_part": n_part,
        "n_zero": n_zero,
        "c_all": c_all,
        "c_some": c_some,
        "c_none": c_none,
        "mean_turns": sum(turns_list) / len(turns_list),
        "mean_calls": sum(calls_list) / len(calls_list),
        "mean_tokens": sum(att_tokens) / len(att_tokens),
        "mean_duration_s": sum(dur_list) / len(dur_list),
        "mean_turns_when_solved": (sum(turns_solved) / len(turns_solved)) if turns_solved else 0.0,
        "terminations": dict(terms),
        "tool_calls": dict(tool_calls),
        "tool_attempts_used": dict(tool_att_used),
        "tokens": {
            "total": total_tok,
            "prompt": prompt_tok,
            "cached": cached_tok,
            "cache_hit_pct": cache_hit_pct,
            "new_prefill": new_prefill_tok,
            "generated": gen_tok,
            "draft_n": draft_n,
            "draft_acc": draft_acc,
            "mtp_acc_pct": mtp_acc_pct,
            "prefill_tps": prefill_tps,
            "decode_tps": decode_tps,
            "prefill_tps_p50": pct(per_turn_prefill_tps, 0.50),
            "prefill_tps_p90": pct(per_turn_prefill_tps, 0.90),
            "decode_tps_p50": pct(per_turn_decode_tps, 0.50),
            "decode_tps_p90": pct(per_turn_decode_tps, 0.90),
            "decode_tps_p99": pct(per_turn_decode_tps, 0.99),
            "prefill_slot_h": prompt_ms_sum / 3_600_000.0,
            "decode_slot_h": pred_ms_sum / 3_600_000.0,
        },
        "per_scenario_macro": per_scen_macro,
        "per_scenario_full": per_scen_full,
        "per_scenario_turns": per_scen_turns,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()

    rng = random.Random(SEED)
    runs: dict[str, dict[str, object]] = {}

    for pt in POINTS:
        pid = str(pt["id"])
        rdir = find_run_dir(pt)
        if rdir is None:
            if args.allow_partial:
                print(f"[SKIP] missing {pid}")
                continue
            raise SystemExit(f"Missing run directory for {pid}")
        runs[pid] = analyze_run(pt, rdir, rng)

    # Compute retention vs Q8_0 for each family when Q8_0 is available
    q8_map = {
        "gemma-4-e2b": "gemma-4-e2b-q8",
        "gemma-4-e4b": "gemma-4-e4b-q8",
        "qwen35-4b": "qwen35-4b-q8",
        "qwen35-9b": "qwen35-9b-q8",
    }
    q4_map = {
        "gemma-4-e2b": "gemma-4-e2b",
        "gemma-4-e4b": "gemma-4-e4b",
        "qwen35-4b": "qwen35-4b",
        "qwen35-9b": "qwen35-9b",
    }
    for pid, r in runs.items():
        fam = str(r["family"])
        q8_id = q8_map[fam]
        if q8_id in runs:
            q8_m = runs[q8_id]["macro_ci"][0]
            r["retention_vs_q8_pct"] = (r["macro_ci"][0] / q8_m * 100.0) if q8_m > 0 else 0.0
        else:
            r["retention_vs_q8_pct"] = None

    # Within-family paired contrasts (vs Q4 anchor and vs Q8_0 ceiling)
    within_family: dict[str, dict[str, object]] = {}
    for fam in ["gemma-4-e2b", "gemma-4-e4b", "qwen35-4b", "qwen35-9b"]:
        q4_id = q4_map[fam]
        q8_id = q8_map[fam]
        fam_out: dict[str, object] = {}
        for pt in POINTS:
            if pt["family"] != fam:
                continue
            pid = str(pt["id"])
            if pid not in runs:
                continue
            entry: dict[str, object] = {}
            if pid != q4_id and q4_id in runs:
                entry["minus_q4_macro"] = paired_ci(runs[pid]["per_scenario_macro"], runs[q4_id]["per_scenario_macro"], rng)
                entry["minus_q4_full"] = paired_ci(runs[pid]["per_scenario_full"], runs[q4_id]["per_scenario_full"], rng)
            if pid != q8_id and q8_id in runs:
                entry["minus_q8_macro"] = paired_ci(runs[pid]["per_scenario_macro"], runs[q8_id]["per_scenario_macro"], rng)
                entry["minus_q8_full"] = paired_ci(runs[pid]["per_scenario_full"], runs[q8_id]["per_scenario_full"], rng)
            fam_out[pid] = entry
        within_family[fam] = fam_out

    # QAT vs PTQ contrasts on Gemma 4 E4B
    qat_vs_ptq: dict[str, object] = {}
    if "gemma-4-e4b" in runs and "gemma-4-e4b-ptq-q4" in runs:
        qat_vs_ptq["q4_qat_minus_ptq_macro"] = paired_ci(
            runs["gemma-4-e4b"]["per_scenario_macro"], runs["gemma-4-e4b-ptq-q4"]["per_scenario_macro"], rng
        )
        qat_vs_ptq["q4_qat_minus_ptq_full"] = paired_ci(
            runs["gemma-4-e4b"]["per_scenario_full"], runs["gemma-4-e4b-ptq-q4"]["per_scenario_full"], rng
        )
    if "gemma-4-e4b-qat-q2" in runs and "gemma-4-e4b-ptq-q2" in runs:
        qat_vs_ptq["q2_qat_minus_ptq_macro"] = paired_ci(
            runs["gemma-4-e4b-qat-q2"]["per_scenario_macro"], runs["gemma-4-e4b-ptq-q2"]["per_scenario_macro"], rng
        )
        qat_vs_ptq["q2_qat_minus_ptq_full"] = paired_ci(
            runs["gemma-4-e4b-qat-q2"]["per_scenario_full"], runs["gemma-4-e4b-ptq-q2"]["per_scenario_full"], rng
        )

    # Cross-model iso-VRAM contrasts
    iso_pairs = [
        ("qwen4b_q2_vs_e2b_qat_q2", "qwen35-4b-q2", "gemma-4-e2b-qat-q2"),
        ("qwen4b_q2_vs_e2b_q4",     "qwen35-4b-q2", "gemma-4-e2b"),
        ("qwen4b_q2_vs_e2b_q8",     "qwen35-4b-q2", "gemma-4-e2b-q8"),
        ("qwen4b_q4_vs_e4b_q8",     "qwen35-4b",    "gemma-4-e4b-q8"),
        ("qwen9b_q2_vs_e4b_qat_q4", "qwen35-9b-q2", "gemma-4-e4b"),
        ("qwen9b_q2_vs_e4b_ptq_q4", "qwen35-9b-q2", "gemma-4-e4b-ptq-q4"),
        ("qwen9b_q2_vs_qwen4b_q4",  "qwen35-9b-q2", "qwen35-4b"),
        ("qwen9b_q3_vs_qwen4b_q8",  "qwen35-9b-q3", "qwen35-4b-q8"),
        ("qwen9b_q3_vs_qwen4b_q4",  "qwen35-9b-q3", "qwen35-4b"),
        ("qwen9b_q3_vs_e4b_q8",     "qwen35-9b-q3", "gemma-4-e4b-q8"),
        ("qwen9b_q4_vs_qwen4b_q8",  "qwen35-9b",    "qwen35-4b-q8"),
    ]
    iso_vram: dict[str, object] = {}
    for key, a_id, b_id in iso_pairs:
        if a_id in runs and b_id in runs:
            iso_vram[key] = {
                "a": a_id,
                "b": b_id,
                "a_gib": runs[a_id]["gguf"]["size_gib"],
                "b_gib": runs[b_id]["gguf"]["size_gib"],
                "macro_diff": paired_ci(runs[a_id]["per_scenario_macro"], runs[b_id]["per_scenario_macro"], rng),
                "full_diff": paired_ci(runs[a_id]["per_scenario_full"], runs[b_id]["per_scenario_full"], rng),
            }

    # Four-model mean curve (Q2, Q4, Q8 using QAT for Gemma 4 & UD/K_M for Qwen3.5)
    four_model_mean: dict[str, object] = {}
    q2_ids = ["gemma-4-e2b-qat-q2", "gemma-4-e4b-qat-q2", "qwen35-4b-q2", "qwen35-9b-q2"]
    q4_ids = ["gemma-4-e2b", "gemma-4-e4b", "qwen35-4b", "qwen35-9b"]
    q8_ids = ["gemma-4-e2b-q8", "gemma-4-e4b-q8", "qwen35-4b-q8", "qwen35-9b-q8"]
    if all(i in runs for i in q2_ids + q4_ids + q8_ids):
        scenarios = sorted(runs[q4_ids[0]]["per_scenario_macro"])
        def mean_by_scen(ids: list[str], field: str) -> dict[str, float]:
            return {s: sum(runs[i][field][s] for i in ids) / len(ids) for s in scenarios}
        q2_m, q4_m, q8_m = mean_by_scen(q2_ids, "per_scenario_macro"), mean_by_scen(q4_ids, "per_scenario_macro"), mean_by_scen(q8_ids, "per_scenario_macro")
        q2_f, q4_f, q8_f = mean_by_scen(q2_ids, "per_scenario_full"), mean_by_scen(q4_ids, "per_scenario_full"), mean_by_scen(q8_ids, "per_scenario_full")
        four_model_mean = {
            "q2_macro": bootstrap_mean_ci([q2_m[s] for s in scenarios], rng),
            "q4_macro": bootstrap_mean_ci([q4_m[s] for s in scenarios], rng),
            "q8_macro": bootstrap_mean_ci([q8_m[s] for s in scenarios], rng),
            "q4_minus_q8_macro": paired_ci(q4_m, q8_m, rng),
            "q2_minus_q4_macro": paired_ci(q2_m, q4_m, rng),
            "q2_minus_q8_macro": paired_ci(q2_m, q8_m, rng),
            "q4_minus_q8_full": paired_ci(q4_f, q8_f, rng),
            "q2_minus_q4_full": paired_ci(q2_f, q4_f, rng),
            "q4_retention_of_q8_pct": (sum(q4_m.values()) / sum(q8_m.values()) * 100.0),
            "q2_retention_of_q8_pct": (sum(q2_m.values()) / sum(q8_m.values()) * 100.0),
        }

    # Totals for new runs vs all 15 runs
    def sum_totals(subset: list[dict[str, object]]) -> dict[str, object]:
        p_tok = sum(r["tokens"]["prompt"] for r in subset)
        c_tok = sum(r["tokens"]["cached"] for r in subset)
        np_tok = sum(r["tokens"]["new_prefill"] for r in subset)
        g_tok = sum(r["tokens"]["generated"] for r in subset)
        dn = sum(r["tokens"]["draft_n"] for r in subset)
        da = sum(r["tokens"]["draft_acc"] for r in subset)
        return {
            "runs": len(subset),
            "attempts": sum(r["attempts"] for r in subset),
            "infra_errors": sum(r["infra_errors"] for r in subset),
            "agent_errors": sum(r["agent_errors"] for r in subset),
            "total_tokens": p_tok + g_tok,
            "prompt_tokens": p_tok,
            "cached_tokens": c_tok,
            "new_prefill_tokens": np_tok,
            "generated_tokens": g_tok,
            "draft_n": dn,
            "draft_acc": da,
            "cache_hit_pct": (c_tok / p_tok * 100.0) if p_tok else 0.0,
            "mtp_acc_pct": (da / dn * 100.0) if dn else 0.0,
            "prefill_slot_h": sum(r["tokens"]["prefill_slot_h"] for r in subset),
            "decode_slot_h": sum(r["tokens"]["decode_slot_h"] for r in subset),
        }

    new_runs = [r for r in runs.values() if r["source"] == "new"]
    all_runs = list(runs.values())

    speed_sweep_path = QUANT_RAW / "speed-sweep-rtx3090-b13741.json"
    controlled_speed = json.loads(speed_sweep_path.read_text()) if speed_sweep_path.exists() else None

    summary = {
        "totals_new": sum_totals(new_runs),
        "totals_all_15": sum_totals(all_runs),
        "four_model_mean": four_model_mean,
        "within_family": within_family,
        "qat_vs_ptq": qat_vs_ptq,
        "iso_vram": iso_vram,
        "controlled_speed_sweep": controlled_speed,
        "runs": runs,
    }

    out_path = QUANT_DIR / "analysis_summary.json"
    out_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"Wrote {out_path} ({len(runs)}/15 points)")
    print(f"New runs: {summary['totals_new']['runs']} runs, {summary['totals_new']['attempts']} attempts, "
          f"{summary['totals_new']['total_tokens']/1e6:.2f}M tokens, "
          f"{summary['totals_new']['cache_hit_pct']:.1f}% cache hit, "
          f"{summary['totals_new']['mtp_acc_pct']:.1f}% MTP acc, "
          f"infra_err={summary['totals_new']['infra_errors']} agent_err={summary['totals_new']['agent_errors']}")
    print()
    print(f"{'Profile':20s} {'GiB':>5s} {'Build':>6s} {'Macro':>6s} {'Full':>7s} {'RetQ8':>6s} {'Turns':>5s} {'Tok/a':>6s} {'Pref t/s':>8s} {'Dec t/s':>7s} {'MTP%':>5s}")
    for pt in POINTS:
        pid = str(pt["id"])
        if pid not in runs:
            continue
        r = runs[pid]
        t = r["tokens"]
        ret = f"{r['retention_vs_q8_pct']:.1f}%" if r["retention_vs_q8_pct"] is not None else "  n/a"
        print(f"{pid:20s} {r['gguf']['size_gib']:5.2f} {r['llama_build']:>6s} {r['macro_ci'][0]:6.3f} {r['n_full']:3d}/120 {ret:>6s} {r['mean_turns']:5.1f} {r['mean_tokens']/1000:5.1f}K {t['prefill_tps']:8.0f} {t['decode_tps']:7.1f} {t['mtp_acc_pct']:5.1f}")


if __name__ == "__main__":
    main()
