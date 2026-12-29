#!/usr/bin/env python3
"""Run the 4 Development empty-index RAG control runs on one Vast.ai RTX 3090.

Uses the frozen local benchmark/corpus/empty/rag-windows.sqlite index via
docs/research/rag-development-evaluation/candidates/empty.yaml at the frozen
benchmark commit without modifying main. Always destroys the rented GPU in a
finally block.
"""

from __future__ import annotations

import datetime as dt
import fcntl
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = next(p for p in Path(__file__).resolve().parents if (p / ".git").exists())
STATE_FILE = REPO_ROOT / "benchmark" / "results" / "final-run-state.json"
ARTIFACTS_ROOT = REPO_ROOT / "benchmark" / "results" / "final-artifacts" / "development"
DOCS_RAW_ROOT = REPO_ROOT / "docs" / "research" / "final-evaluation" / "raw" / "development"
EMPTY_CONFIG = "docs/research/rag-development-evaluation/candidates/empty.yaml"
MODELS = ["gemma-4-e2b", "gemma-4-e4b", "qwen35-4b", "qwen35-9b"]
GPU_NAME = "RTX 3090"
MAX_PRICE = "0.30"
SLOTS = "4"
PARALLEL = "2"


def log(msg: str) -> None:
    ts = dt.datetime.now().strftime("%H:%M:%S")
    print(f"{ts} [empty-rag] {msg}", flush=True)


def vast_api_key() -> str:
    return (Path.home() / ".config" / "vastai" / "vast_api_key").read_text(encoding="utf-8").strip()


def record_state(entry: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    lock_path = STATE_FILE.with_suffix(".lock")
    with lock_path.open("w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        try:
            state = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {"runs": []}
            state.setdefault("runs", []).append(entry)
            tmp = STATE_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
            tmp.replace(STATE_FILE)
        finally:
            fcntl.flock(lf, fcntl.LOCK_UN)


def completed_empty_models() -> set[str]:
    if not STATE_FILE.exists():
        return set()
    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {
        r["model"]
        for r in state.get("runs", [])
        if r.get("phase") == "development" and r.get("condition") == "empty-rag" and r.get("status") == "success"
    }


def vast_down(instance_id: int, env: dict[str, str]) -> None:
    log(f"Destroying Vast.ai instance {instance_id}...")
    res = subprocess.run(
        ["uv", "run", "--project", "inference", "python", "-m", "inference.vast", "down", str(instance_id)],
        cwd=REPO_ROOT,
        env=env,
        text=True,
        check=False,
    )
    if res.returncode == 0:
        log(f"Instance {instance_id} destroyed cleanly.")
    else:
        log(f"WARNING: failed to destroy {instance_id} (rc={res.returncode})!")


def verify_run(run_dir: Path) -> tuple[bool, int, int, int, int, str]:
    res_path = run_dir / "results.json"
    if not res_path.exists():
        return False, 0, 46, 0, 46, "missing"
    raw = json.loads(res_path.read_text(encoding="utf-8"))
    rec = int(raw.get("attempts_recorded") or 0)
    exp = int(raw.get("expected_attempts") or 46)
    errs = int(raw.get("error_count") or 0)
    st = str(raw.get("state") or "")
    timeout_errs = 0
    if errs > 0:
        for ap in run_dir.glob("*/*/*.json"):
            try:
                ad = json.loads(ap.read_text(encoding="utf-8"))
            except Exception:
                continue
            if ad.get("error") and (ad.get("agent") or {}).get("termination") == "timeout":
                timeout_errs += 1
    infra_errs = max(0, errs - timeout_errs)
    ok = st == "completed" and rec == 46 and exp == 46 and infra_errs == 0
    return ok, rec, exp, timeout_errs, infra_errs, st


def main() -> None:
    done = completed_empty_models()
    pending = [m for m in MODELS if m not in done]
    if not pending:
        log("All 4 empty-rag runs are already verified!")
        return

    empty_db = REPO_ROOT / "benchmark" / "corpus" / "empty" / "rag-windows.sqlite"
    if not empty_db.exists():
        raise SystemExit(f"Missing frozen empty index: {empty_db}")

    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip()
    llama_key = secrets.token_hex(24)
    env = os.environ.copy()
    env["VAST_API_KEY"] = vast_api_key()
    env["LLAMA_API_KEY"] = llama_key

    staging = REPO_ROOT / "benchmark" / "results" / "empty-rag-server"
    staging.mkdir(parents=True, exist_ok=True)
    server_json = staging / "server-vast.json"
    instance_id: int | None = None

    def handle_sig(_signum: int, _frame: object) -> None:
        raise KeyboardInterrupt()

    signal.signal(signal.SIGTERM, handle_sig)

    try:
        log(f"Renting 1 RTX 3090 (<= ${MAX_PRICE}/h, slots={SLOTS}) for empty-rag: {', '.join(pending)}")
        up_cmd = [
            "uv",
            "run",
            "--project",
            "inference",
            "--locked",
            "python",
            "-m",
            "inference.vast",
            "up",
            "--gpu",
            GPU_NAME,
            "--max-price",
            MAX_PRICE,
            "--profiles",
            ",".join(pending),
            "--slots",
            SLOTS,
            "--commit",
            commit,
            "--label",
            f"benchmark-empty-rag-{int(time.time())}",
            "--server-json",
            str(server_json),
        ]
        up_res = subprocess.run(up_cmd, cwd=REPO_ROOT, env=env, text=True, stdout=subprocess.PIPE, stderr=None, check=False)
        if up_res.returncode != 0:
            log(f"inference.vast up failed (rc={up_res.returncode}). stdout:\n{up_res.stdout}")
            raise SystemExit(up_res.returncode)
        kv: dict[str, str] = {}
        for line in up_res.stdout.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                kv[k.strip()] = v.strip()
        instance_id = int(kv["VAST_INSTANCE"])
        llama_url = kv["LLAMA_BASE_URL"]
        embed_url = kv["EMBEDDING_BASE_URL"]
        sv = json.loads(server_json.read_text(encoding="utf-8"))
        dph = (sv.get("instance") or {}).get("dph_total")
        geo = (sv.get("instance") or {}).get("geolocation")
        end_date = (sv.get("instance") or {}).get("end_date")
        rem_h = (end_date - time.time()) / 3600.0 if end_date else None
        log(f"Server ready! instance={instance_id} geo={geo} dph=${dph:.3f}/h rem_h={rem_h:.1f}h" if rem_h else f"Server ready! instance={instance_id} geo={geo}")

        for idx, model in enumerate(pending, start=1):
            log(f"=== [{idx}/{len(pending)}] development · empty-rag · {model} (46 scenarios × 1) ===")
            before_runs = {p.name for p in (REPO_ROOT / "benchmark" / "results").glob("run-*") if p.is_dir()}
            t0 = time.time()
            bench_env = env.copy()
            bench_env["LLAMA_BASE_URL"] = llama_url
            bench_env["EMBEDDING_BASE_URL"] = embed_url
            cmd = [
                "make",
                "benchmark",
                f"MODEL_PROFILE=benchmark/model-profiles/{model}.env",
                "AGENT=rag",
                f"CONFIG={EMPTY_CONFIG}",
                "SCENARIO=scenarios/",
                "REPEAT=1",
                f"BENCHMARK_PARALLEL={PARALLEL}",
                f"LLAMA_PARALLEL={PARALLEL}",
            ]
            res = subprocess.run(cmd, cwd=REPO_ROOT, env=bench_env, check=False)
            elapsed_min = round((time.time() - t0) / 60.0, 1)
            subprocess.run(["make", "docker-cleanup"], cwd=REPO_ROOT, check=False)

            after_runs = sorted(
                p for p in (REPO_ROOT / "benchmark" / "results").glob("run-*") if p.is_dir() and p.name not in before_runs
            )
            if not after_runs:
                log(f"ERROR: No run-* directory produced for {model} (rc={res.returncode})!")
                continue
            run_dir = after_runs[-1]
            ok, rec, exp, t_errs, i_errs, st = verify_run(run_dir)

            art_dest = ARTIFACTS_ROOT / model / f"empty-rag-local-{run_dir.name}"
            art_dest.mkdir(parents=True, exist_ok=True)
            moved_run = art_dest / run_dir.name
            shutil.move(str(run_dir), str(moved_run))
            shutil.copy2(server_json, art_dest / "server-vast.json")

            record_state(
                {
                    "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                    "phase": "development",
                    "model": model,
                    "condition": "empty-rag",
                    "repeat": 1,
                    "run_id": f"local-{run_dir.name}",
                    "conclusion": "success" if ok else "failure",
                    "instance_id": instance_id,
                    "status": "success" if ok else "failed",
                    "elapsed_min": elapsed_min,
                    "artifact_dir": str(art_dest.relative_to(REPO_ROOT)),
                    "attempts_recorded": rec,
                    "expected_attempts": exp,
                    "error_count": t_errs + i_errs,
                    "timeout_errors": t_errs,
                    "infra_errors": i_errs,
                    "state": st,
                    "verified": ok,
                    "gpu_geo": geo,
                    "dph_total": dph,
                }
            )
            if ok:
                raw_dest = DOCS_RAW_ROOT / model / "empty-rag"
                raw_dest.mkdir(parents=True, exist_ok=True)
                shutil.copytree(moved_run, raw_dest / run_dir.name)
                shutil.copy2(server_json, raw_dest / "server-vast.json")
                log(f"VERIFIED & SYNCED {model}/empty-rag: {rec}/{exp} (timeouts={t_errs}, infra={i_errs}) in {elapsed_min}m -> {raw_dest.relative_to(REPO_ROOT)}")
            else:
                log(f"CHECK NEEDED {model}/empty-rag: state={st} {rec}/{exp} timeouts={t_errs} infra={i_errs} in {elapsed_min}m")
    except KeyboardInterrupt:
        log("Interrupted — cleaning up GPU & containers...")
    finally:
        subprocess.run(["make", "docker-cleanup"], cwd=REPO_ROOT, check=False)
        if instance_id is not None:
            vast_down(instance_id, env)


if __name__ == "__main__":
    main()
