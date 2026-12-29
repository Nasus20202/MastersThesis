#!/usr/bin/env python3
"""Orchestrator for the #30 final benchmark run on Vast.ai RTX 3090.

Local helper script (intentionally untracked). Strictly score-blind (never
reads or prints scores) and guards against leaving Vast.ai GPUs billing.
Supports both interactive single-model rentals and staggered multi-model
parallel rentals (1 reused RTX 3090 per model).
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import fcntl
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

REPO_ROOT = next(p for p in Path(__file__).resolve().parents if (p / ".git").exists())
STATE_FILE = REPO_ROOT / "benchmark" / "results" / "final-run-state.json"
ARTIFACTS_ROOT = REPO_ROOT / "benchmark" / "results" / "final-artifacts"
DOCS_RAW_ROOT = REPO_ROOT / "docs" / "research" / "final-evaluation" / "raw"
WORKFLOW_FILE = "benchmark-vast.yaml"
GPU_NAME = "RTX 3090"
MAX_PRICE = 0.30
GITHUB_PRO_JOB_CAP = 40
BUDGET_GATE_USD = 8.00
PARALLEL_STAGGER_SECONDS = 45
POLL_INTERVAL_SECONDS = 30
LOG_FILE = REPO_ROOT / "benchmark" / "results" / "final-run-orchestrator.log"

DRY_RUN_SCENARIOS = (
    "scenarios/configuration/secret-ref-mismatch/scenario.yaml "
    "scenarios/networking/service-targetport-mismatch/scenario.yaml"
)
EMPTY_RAG_CONFIG = "docs/research/rag-development-evaluation/candidates/empty.yaml"


@dataclasses.dataclass(frozen=True)
class ModelProfile:
    name: str
    lora_profile: str
    slots: int
    shards: int
    benchmark_parallel: int
    agent_parallel: int
    dev_slots: int
    dev_shards: int
    dev_benchmark_parallel: int
    dev_agent_parallel: int
    held_out_hours: str
    dev_hours: str

    def concurrency_for(self, phase: str) -> tuple[int, int, int, int]:
        """Return (slots, shards, benchmark_parallel, agent_parallel) for the phase."""
        if phase == "development":
            return (
                self.dev_slots,
                self.dev_shards,
                self.dev_benchmark_parallel,
                self.dev_agent_parallel,
            )
        return (self.slots, self.shards, self.benchmark_parallel, self.agent_parallel)


# Optimal RTX 3090 (24 GB) concurrency profiles:
# - Held-out: 25/40 GH Pro shard jobs (8+6+6+5), consistent across all 6 conditions for RQ4 timings.
# - Development: 32/40 GH Pro shard jobs (9+12+6+5), enforcing slots >= shards per benchmark-shards.yaml
#   while keeping VRAM identical on Qwen (6/5 slots) and E4B (12 slots) and safe on E2B (18 slots).
MODELS: list[ModelProfile] = [
    ModelProfile("gemma-4-e2b", "gemma-4-e2b-lora-qwen35-9b-data", 16, 8, 2, 2, 18, 9, 2, 2, "~3.5-4.5 h", "~1.3-1.7 h"),
    ModelProfile("gemma-4-e4b", "gemma-4-e4b-lora-qwen35-9b-data", 12, 6, 2, 2, 12, 12, 2, 1, "~4.1-5.4 h", "~1.4-1.9 h"),
    ModelProfile("qwen35-4b", "qwen35-4b-lora-qwen35-9b-data", 6, 6, 2, 1, 6, 6, 2, 1, "~9.5-12.5 h", "~4.0-5.2 h"),
    ModelProfile("qwen35-9b", "qwen35-9b-lora-qwen35-9b-data", 5, 5, 2, 1, 5, 5, 2, 1, "~7.5-10.0 h", "~3.8-5.0 h"),
]
MODELS_BY_NAME = {m.name: m for m in MODELS}

CONDITIONS = ["baseline", "prompt", "skill", "rag", "harness", "fine-tuning"]
ALL_CONDITIONS = [*CONDITIONS, "empty-rag"]

USE_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
PRINT_LOCK = threading.Lock()


def c(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text


def bold(s: str) -> str:
    return c(s, "1")


def dim(s: str) -> str:
    return c(s, "2")


def green(s: str) -> str:
    return c(s, "32")


def yellow(s: str) -> str:
    return c(s, "33")


def red(s: str) -> str:
    return c(s, "31")


def cyan(s: str) -> str:
    return c(s, "36")


def log_line(prefix: str, msg: str) -> None:
    ts = dt.datetime.now().strftime("%H:%M:%S")
    with PRINT_LOCK:
        print(f"{dim(ts)} {prefix} {msg}", flush=True)
        try:
            LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
            # Strip ANSI escape codes for clean plain-text log file
            plain = f"{ts} {prefix} {msg}"
            while "\033[" in plain:
                start = plain.index("\033[")
                end = plain.find("m", start)
                if end == -1:
                    break
                plain = plain[:start] + plain[end + 1 :]
            with LOG_FILE.open("a", encoding="utf-8") as lf:
                lf.write(plain + "\n")
        except Exception:
            pass


def banner(title: str) -> None:
    line = "=" * 72
    with PRINT_LOCK:
        print(f"\n{cyan(line)}\n{bold(title)}\n{cyan(line)}", flush=True)


def run_cmd(
    cmd: list[str],
    *,
    check: bool = True,
    capture: bool = True,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        text=True,
        capture_output=capture,
        check=check,
        env=merged_env,
    )


# ---------------------------------------------------------------------------
# Git / Vast.ai / GitHub helpers
# ---------------------------------------------------------------------------


def git_status_info() -> tuple[str, str, bool]:
    branch = run_cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    commit = run_cmd(["git", "rev-parse", "--short", "HEAD"]).stdout.strip()
    porcelain = run_cmd(["git", "status", "--porcelain", "--untracked-files=no"]).stdout.strip()
    return branch, commit, porcelain == ""


def vast_balance() -> float | None:
    try:
        out = run_cmd(["uv", "run", "--project", "inference", "vastai", "show", "user", "--raw"]).stdout
        val = json.loads(out).get("credit")
        return float(val) if val is not None else None
    except Exception:
        return None


def vast_instances() -> list[dict[str, Any]]:
    try:
        out = run_cmd(["uv", "run", "--project", "inference", "vastai", "show", "instances", "--raw"]).stdout
        data = json.loads(out)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def vast_destroy(instance_id: int, prefix: str = "") -> bool:
    tag = prefix or yellow("[vast]")
    log_line(tag, yellow(f"Destroying Vast.ai instance {instance_id}..."))
    key_path = Path.home() / ".config" / "vastai" / "vast_api_key"
    env = {"VAST_API_KEY": key_path.read_text(encoding="utf-8").strip()} if key_path.exists() else None
    res = run_cmd(
        ["uv", "run", "--project", "inference", "python", "-m", "inference.vast", "down", str(instance_id)],
        check=False,
        env=env,
    )
    if res.returncode == 0:
        log_line(tag, green(f"Instance {instance_id} destroyed."))
        return True
    log_line(tag, red(f"Failed to destroy {instance_id}: {res.stderr.strip() or res.stdout.strip()}"))
    return False


def vast_offers() -> str:
    res = run_cmd(
        [
            "uv",
            "run",
            "--project",
            "inference",
            "python",
            "-m",
            "inference.vast",
            "plan",
            "--gpu",
            GPU_NAME,
            "--max-price",
            str(MAX_PRICE),
        ],
        check=False,
        env={"VAST_API_KEY": ""},
    )
    if res.returncode != 0:
        return red(f"Could not query offers: {res.stderr.strip() or res.stdout.strip()}")
    return res.stdout.strip() or yellow(f"No {GPU_NAME} offers <= ${MAX_PRICE:.2f}/h right now.")


def gh_active_runs() -> list[dict[str, Any]]:
    try:
        out = run_cmd(
            [
                "gh",
                "run",
                "list",
                "--workflow",
                WORKFLOW_FILE,
                "--limit",
                "25",
                "--json",
                "databaseId,status,conclusion,displayTitle,createdAt,url",
            ]
        ).stdout
        runs = json.loads(out)
        return [r for r in runs if r.get("status") in {"queued", "in_progress", "waiting", "pending"}]
    except Exception:
        return []


def gh_active_job_count(active_runs: list[dict[str, Any]]) -> int:
    total = 0
    for r in active_runs:
        try:
            out = run_cmd(["gh", "run", "view", str(r["databaseId"]), "--json", "jobs"]).stdout
            jobs = json.loads(out).get("jobs", [])
            total += sum(1 for j in jobs if j.get("status") in {"queued", "in_progress"})
        except Exception:
            pass
    return total


def gh_cancel_run(run_id: int, prefix: str = "") -> None:
    tag = prefix or yellow("[gh]")
    log_line(tag, yellow(f"Cancelling GitHub Actions run {run_id}..."))
    run_cmd(["gh", "run", "cancel", str(run_id)], check=False)


# ---------------------------------------------------------------------------
# Persistent local state (gitignored under benchmark/results/)
# ---------------------------------------------------------------------------


def _default_state() -> dict[str, Any]:
    return {"runs": []}


def load_state() -> dict[str, Any]:
    if not STATE_FILE.exists():
        return _default_state()
    try:
        with STATE_FILE.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return _default_state()


def record_run_state(entry: dict[str, Any]) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    lock_path = STATE_FILE.with_suffix(".lock")
    with lock_path.open("w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        try:
            state = load_state()
            state.setdefault("runs", []).append(entry)
            tmp = STATE_FILE.with_suffix(".tmp")
            with tmp.open("w", encoding="utf-8") as f:
                json.dump(state, f, indent=2)
            tmp.replace(STATE_FILE)
        finally:
            fcntl.flock(lf, fcntl.LOCK_UN)


def completed_keys(state: dict[str, Any]) -> dict[tuple[str, str, str], list[dict[str, Any]]]:
    out: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for r in state.get("runs", []):
        if r.get("status") == "success":
            key = (r.get("phase", ""), r.get("model", ""), r.get("condition", ""))
            out.setdefault(key, []).append(r)
    return out


# ---------------------------------------------------------------------------
# Input helpers
# ---------------------------------------------------------------------------


def ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    try:
        val = input(f"{bold(prompt)}{suffix}: ").strip()
    except EOFError:
        return default
    return val if val else default


def ask_yes_no(prompt: str, *, default: bool = False) -> bool:
    hint = "Y/n" if default else "y/N"
    while True:
        ans = ask(f"{prompt} ({hint})").lower()
        if not ans:
            return default
        if ans in {"y", "yes"}:
            return True
        if ans in {"n", "no"}:
            return False
        print("Please answer y or n.")


def pick_one(prompt: str, options: list[tuple[str, str]], default_idx: int = 1) -> str:
    print(f"\n{bold(prompt)}")
    for idx, (_, label) in enumerate(options, start=1):
        print(f"  [{idx}] {label}")
    while True:
        raw = ask("Choose number", str(default_idx))
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1][0]
        print(red(f"Enter a number between 1 and {len(options)}."))


# ---------------------------------------------------------------------------
# Artifact download & strictly score-blind verification
# ---------------------------------------------------------------------------


def download_and_verify(
    run_id: int,
    phase: str,
    model_name: str,
    condition: str,
    expected_attempts: int | None,
    prefix: str = "",
) -> dict[str, Any]:
    tag = prefix or cyan(f"[{model_name}]")
    dest = ARTIFACTS_ROOT / phase / model_name / f"{condition}-run-{run_id}"
    dest.mkdir(parents=True, exist_ok=True)
    log_line(tag, cyan(f"Downloading artifacts for run {run_id} -> {dest.relative_to(REPO_ROOT)}"))

    res_main = run_cmd(
        ["gh", "run", "download", str(run_id), "-n", "benchmark-results", "-D", str(dest)],
        check=False,
    )
    if res_main.returncode != 0:
        log_line(tag, yellow(f"benchmark-results unavailable ({res_main.stderr.strip()}); trying shard artifacts..."))
        shards_dir = dest / "shards"
        shards_dir.mkdir(parents=True, exist_ok=True)
        run_cmd(
            ["gh", "run", "download", str(run_id), "-p", "benchmark-results-*", "-D", str(shards_dir)],
            check=False,
        )

    # benchmark-results already bundles server-vast.json; only fetch inference-server if absent.
    if not list(dest.rglob("server-vast.json")):
        srv_dir = dest / "inference-server"
        srv_dir.mkdir(parents=True, exist_ok=True)
        run_cmd(
            ["gh", "run", "download", str(run_id), "-n", "inference-server", "-D", str(srv_dir)],
            check=False,
        )

    summary: dict[str, Any] = {
        "artifact_dir": str(dest.relative_to(REPO_ROOT)),
        "attempts_recorded": None,
        "expected_attempts": expected_attempts,
        "error_count": None,
        "state": None,
        "verified": False,
        "instance_id": None,
    }

    server_files = list(dest.rglob("server-vast.json"))
    if server_files:
        try:
            sv = json.loads(server_files[0].read_text(encoding="utf-8"))
            inst = sv.get("instance") or {}
            summary["instance_id"] = inst.get("id")
            summary["gpu_geo"] = inst.get("geolocation")
            summary["dph_total"] = inst.get("dph_total")
        except Exception:
            pass

    # Strictly score-blind check: ONLY read counts, error_count, and state (never by_condition/scores).
    res_files = list(dest.rglob("results.json"))
    if not res_files:
        log_line(tag, red("WARNING: No results.json found in downloaded artifacts!"))
        return summary

    try:
        raw = json.loads(res_files[0].read_text(encoding="utf-8"))
        rec = raw.get("attempts_recorded")
        exp = raw.get("expected_attempts")
        errs = raw.get("error_count") or 0
        st = raw.get("state")
        ok_count = (expected_attempts is None or rec == expected_attempts) and (exp is None or rec == exp)

        # Classify error_count strictly score-blind (termination/error only, never scores).
        # Valid per-attempt timeouts (agent.termination == "timeout") are valid results per #30.
        timeout_errors = 0
        infra_errors = errs
        if errs > 0:
            run_dir = res_files[0].parent
            for attempt_path in run_dir.glob("*/*/*.json"):
                try:
                    adata = json.loads(attempt_path.read_text(encoding="utf-8"))
                except Exception:
                    continue
                if adata.get("error"):
                    agent_obj = adata.get("agent") or {}
                    if agent_obj.get("termination") == "timeout":
                        timeout_errors += 1
            infra_errors = max(0, errs - timeout_errors)

        verified = bool(ok_count and infra_errors == 0 and st == "completed")
        summary.update(
            {
                "attempts_recorded": rec,
                "expected_attempts": exp if exp is not None else expected_attempts,
                "error_count": errs,
                "timeout_errors": timeout_errors,
                "infra_errors": infra_errors,
                "state": st,
                "verified": verified,
            }
        )
        if verified:
            extra = f" ({timeout_errors} valid agent timeout(s), 0 infra errors)" if timeout_errors else ""
            log_line(tag, green(f"VERIFIED (score-blind): state={st}, attempts={rec}/{exp}, errors={errs}{extra}"))
        else:
            log_line(
                tag,
                red(
                    f"CHECK NEEDED (score-blind): state={st}, attempts={rec}/{exp} "
                    f"(planned {expected_attempts}), errors={errs} (timeout={timeout_errors}, infra={infra_errors})"
                ),
            )
    except Exception as e:
        log_line(tag, red(f"Failed to parse results.json: {e}"))

    return summary


# ---------------------------------------------------------------------------
# Dispatch & resilient polling (survives network/API blips without killing GPUs)
# ---------------------------------------------------------------------------


def condition_inputs(profile: ModelProfile, cond: str) -> tuple[str, str, str]:
    """Return (model_arg, agent_arg, config_arg) for a benchmark condition."""
    if cond == "fine-tuning":
        return profile.lora_profile, "prompt", ""
    if cond == "empty-rag":
        return profile.name, "rag", EMPTY_RAG_CONFIG
    return profile.name, cond, ""


def dispatch_and_find_run(
    *,
    phase: str,
    model_arg: str,
    agent_arg: str,
    config_arg: str,
    repeat: int,
    scenario: str,
    profile: ModelProfile,
    instance_id: int | None,
    keep: bool,
    destroy_instance: bool,
    extra_profiles: str,
    prefix: str,
) -> tuple[int, str]:
    before_ids: set[int] = set()
    try:
        out = run_cmd(
            ["gh", "run", "list", "--workflow", WORKFLOW_FILE, "--limit", "25", "--json", "databaseId"]
        ).stdout
        before_ids = {r["databaseId"] for r in json.loads(out)}
    except Exception:
        pass

    slots, shards, bp, ap = profile.concurrency_for(phase)
    cmd = [
        "gh",
        "workflow",
        "run",
        WORKFLOW_FILE,
        "--ref",
        "main",
        "-f",
        f"model={model_arg}",
        "-f",
        f"agent={agent_arg}",
        "-f",
        f"repeat={repeat}",
        "-f",
        f"slots={slots}",
        "-f",
        f"shards={shards}",
        "-f",
        f"benchmark_parallel={bp}",
        "-f",
        f"agent_parallel={ap}",
        "-f",
        f"scenario={scenario}",
    ]
    if config_arg:
        cmd += ["-f", f"config={config_arg}"]
    # Always pass gpu= so GitHub's run-name reflects RTX 3090 even when reusing an instance.
    cmd += ["-f", f"gpu={GPU_NAME}"]
    if instance_id is not None:
        cmd += ["-f", f"instance={instance_id}"]
        if destroy_instance:
            cmd += ["-f", "destroy_instance=true"]
    else:
        cmd += ["-f", f"max_price={MAX_PRICE}"]
        if keep:
            cmd += ["-f", "keep=true"]
        if extra_profiles:
            cmd += ["-f", f"extra_profiles={extra_profiles}"]

    log_line(prefix, dim("$ " + " ".join(cmd)))
    run_cmd(cmd)

    needle_model = f"· {model_arg} ·"
    needle_agent = f"agent={agent_arg}"
    for attempt in range(90):
        time.sleep(2)
        res = run_cmd(
            [
                "gh",
                "run",
                "list",
                "--workflow",
                WORKFLOW_FILE,
                "--limit",
                "25",
                "--json",
                "databaseId,displayTitle,url,status",
            ],
            check=False,
        )
        if res.returncode != 0:
            continue
        new_runs = [r for r in json.loads(res.stdout) if r["databaseId"] not in before_ids]
        for r in new_runs:
            title = r.get("displayTitle", "")
            if needle_model in title and needle_agent in title:
                return r["databaseId"], r.get("url", "")
        # If GitHub Actions delays expanding run-name while queued, accept the unique new queued run after 20s.
        if attempt >= 10 and len(new_runs) == 1 and new_runs[0].get("status") in {"queued", "in_progress", "waiting"}:
            return new_runs[0]["databaseId"], new_runs[0].get("url", "")

    raise RuntimeError("Could not locate the newly dispatched GitHub Actions run within 180s.")


def find_instance_for_run(run_id: int) -> int | None:
    label = f"benchmark-run-{run_id}"
    for inst in vast_instances():
        if inst.get("label") == label:
            return int(inst["id"])
    return None


def poll_run_until_done(
    run_id: int,
    *,
    prefix: str,
    stop_event: threading.Event | None = None,
) -> tuple[bool, str]:
    """Resiliently poll GitHub Actions until status == 'completed'.

    Transient gh/network errors are retried with backoff rather than treating a
    still-running workflow as failed (which would prematurely kill a live GPU).
    """
    last_summary = ""
    consecutive_errors = 0
    started = time.monotonic()

    while True:
        if stop_event is not None and stop_event.is_set():
            return False, "interrupted"

        res = run_cmd(
            ["gh", "run", "view", str(run_id), "--json", "status,conclusion,jobs"],
            check=False,
        )
        if res.returncode != 0:
            consecutive_errors += 1
            backoff = min(120, POLL_INTERVAL_SECONDS * consecutive_errors)
            log_line(
                prefix,
                yellow(f"gh poll transient error #{consecutive_errors} for run {run_id}; retrying in {backoff}s..."),
            )
            if stop_event is not None:
                stop_event.wait(backoff)
            else:
                time.sleep(backoff)
            continue

        consecutive_errors = 0
        try:
            data = json.loads(res.stdout)
        except Exception:
            time.sleep(POLL_INTERVAL_SECONDS)
            continue

        status = data.get("status", "")
        conclusion = data.get("conclusion") or ""
        jobs = data.get("jobs") or []
        shard_jobs = [j for j in jobs if "Shard " in (j.get("name") or "")]
        shards_done = sum(1 for j in shard_jobs if j.get("status") == "completed")
        shards_ok = sum(1 for j in shard_jobs if j.get("conclusion") == "success")
        active_names = [j.get("name", "") for j in jobs if j.get("status") == "in_progress"]
        elapsed_m = (time.monotonic() - started) / 60.0

        summary = (
            f"run {run_id} [{status}] {elapsed_m:4.1f}m | "
            f"shards {shards_done}/{len(shard_jobs)} (ok {shards_ok})"
            if shard_jobs
            else f"run {run_id} [{status}] {elapsed_m:4.1f}m | active: {', '.join(active_names[:3]) or 'queued'}"
        )
        if summary != last_summary:
            log_line(prefix, summary)
            last_summary = summary

        if status == "completed":
            return conclusion == "success", conclusion or "unknown"

        if stop_event is not None:
            stop_event.wait(POLL_INTERVAL_SECONDS)
        else:
            time.sleep(POLL_INTERVAL_SECONDS)


# ---------------------------------------------------------------------------
# Single-model chain execution (shared by interactive & parallel modes)
# ---------------------------------------------------------------------------


def execute_model_chain(
    *,
    phase: str,
    scenario: str,
    profile: ModelProfile,
    selected_conds: list[str],
    repeat: int,
    expected_attempts: int,
    mode: str,
    existing_instance: int | None,
    keep_after: bool,
    interactive: bool,
    start_delay: int = 0,
    stop_event: threading.Event | None = None,
) -> bool:
    prefix = bold(cyan(f"[{profile.name}]"))
    if start_delay > 0:
        log_line(prefix, f"Staggering start by {start_delay}s to avoid Vast.ai offer collision...")
        if stop_event is not None:
            if stop_event.wait(start_delay):
                return False
        else:
            time.sleep(start_delay)

    managed_instance: int | None = existing_instance
    active_run_id: int | None = None
    chain_finished_cleanly = False
    interrupted = False

    try:
        for idx, cond in enumerate(selected_conds):
            if stop_event is not None and stop_event.is_set():
                interrupted = True
                break

            is_last = idx == len(selected_conds) - 1
            model_arg, agent_arg, config_arg = condition_inputs(profile, cond)

            use_instance: int | None = managed_instance if mode == "reuse" else None
            keep = mode == "reuse" and use_instance is None and (not is_last or keep_after)
            destroy_flag = mode == "reuse" and use_instance is not None and is_last and not keep_after

            preload = ""
            if use_instance is None and mode == "reuse":
                if cond != "fine-tuning" and "fine-tuning" in selected_conds:
                    preload = profile.lora_profile
                elif cond == "fine-tuning" and any(x != "fine-tuning" for x in selected_conds):
                    preload = profile.name

            log_line(
                prefix,
                bold(f"=== [{idx + 1}/{len(selected_conds)}] {phase} · {cond} (repeat={repeat}) ==="),
            )
            started_at = time.time()
            run_id, url = dispatch_and_find_run(
                phase=phase,
                model_arg=model_arg,
                agent_arg=agent_arg,
                config_arg=config_arg,
                repeat=repeat,
                scenario=scenario,
                profile=profile,
                instance_id=use_instance,
                keep=keep,
                destroy_instance=destroy_flag,
                extra_profiles=preload,
                prefix=prefix,
            )
            active_run_id = run_id
            log_line(prefix, green(f"Dispatched run {run_id}: {url}"))

            ok, conclusion = poll_run_until_done(run_id, prefix=prefix, stop_event=stop_event)
            elapsed_min = round((time.time() - started_at) / 60.0, 1)

            if conclusion == "interrupted":
                interrupted = True
                break

            active_run_id = None
            art_info = download_and_verify(run_id, phase, profile.name, cond, expected_attempts, prefix=prefix)

            if mode == "reuse" and managed_instance is None and keep:
                for _ in range(3):
                    managed_instance = find_instance_for_run(run_id) or art_info.get("instance_id")
                    if managed_instance:
                        break
                    time.sleep(5)
                if managed_instance:
                    log_line(prefix, cyan(f"Captured live Vast.ai instance ID: {managed_instance}"))
                elif ok and not is_last:
                    log_line(
                        prefix,
                        red("ERROR: Could not resolve kept Vast.ai instance ID after Run 1 — aborting to avoid renting a duplicate GPU!"),
                    )
                    break

            bal_now = vast_balance()
            run_ok = bool(art_info.get("verified")) and (ok or art_info.get("infra_errors") == 0)
            final_status = "success" if run_ok else ("needs_check" if ok else "failed")
            record_run_state(
                {
                    "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                    "phase": phase,
                    "model": profile.name,
                    "condition": cond,
                    "repeat": repeat,
                    "run_id": run_id,
                    "url": url,
                    "conclusion": conclusion,
                    "instance_id": managed_instance if mode == "reuse" else art_info.get("instance_id"),
                    "status": final_status,
                    "elapsed_min": elapsed_min,
                    "balance_after": round(bal_now, 4) if bal_now is not None else None,
                    **{k: v for k, v in art_info.items() if k != "instance_id"},
                }
            )
            if final_status == "success":
                sync_verified_runs(quiet=True)

            if not run_ok:
                log_line(prefix, red(f"Run {run_id} ({cond}) FAILED ({conclusion}) after {elapsed_min} min!"))
                if interactive and mode == "reuse" and managed_instance is not None:
                    live_ids = {int(i["id"]) for i in vast_instances()}
                    if managed_instance in live_ids and not is_last:
                        if ask_yes_no(
                            f"Instance {managed_instance} is STILL RUNNING. Continue to next condition instead of destroying?",
                            default=False,
                        ):
                            continue
                break

            if is_last:
                chain_finished_cleanly = True
                log_line(prefix, green(f"All {len(selected_conds)} runs finished for {profile.name} ({phase})!"))

    except KeyboardInterrupt:
        interrupted = True
        log_line(prefix, red("INTERRUPTED (Ctrl-C)! Running safety cleanup..."))
    finally:
        if interrupted and active_run_id is not None:
            if not interactive or ask_yes_no(f"Cancel active GitHub Actions run {active_run_id}?", default=True):
                gh_cancel_run(active_run_id, prefix=prefix)

        # Discover instance even if interrupted during Run 1 before watch finished!
        if mode == "reuse" and managed_instance is None and active_run_id is not None:
            managed_instance = find_instance_for_run(active_run_id)

        if mode == "reuse" and managed_instance is not None:
            live_ids = {int(i["id"]) for i in vast_instances()}
            if managed_instance in live_ids:
                if keep_after and chain_finished_cleanly and not interrupted:
                    log_line(
                        prefix,
                        yellow(
                            f"Keeping Vast.ai instance {managed_instance} alive as requested (--keep-after). "
                            "Destroy it when finished!"
                        ),
                    )
                elif not interactive or chain_finished_cleanly or interrupted:
                    log_line(prefix, red(f"SAFETY CLEANUP: Vast.ai instance {managed_instance} is still running!"))
                    vast_destroy(managed_instance, prefix=prefix)
                else:
                    if ask_yes_no(f"Destroy Vast.ai instance {managed_instance} now to stop billing?", default=True):
                        vast_destroy(managed_instance, prefix=prefix)
                    else:
                        log_line(prefix, yellow(f"Instance {managed_instance} left running!"))
            else:
                log_line(prefix, green(f"Confirmed: Vast.ai instance {managed_instance} is stopped/destroyed."))

    return chain_finished_cleanly


# ---------------------------------------------------------------------------
# Phase helpers & wizards
# ---------------------------------------------------------------------------


def phase_defaults(phase: str) -> tuple[str, int, int]:
    if phase == "held-out":
        return "scenarios-held-out/", 5, 24
    if phase == "development":
        return "scenarios/", 1, 46
    return DRY_RUN_SCENARIOS, 1, 2


def filter_pending_conditions(phase: str, model_name: str, conds: list[str]) -> list[str]:
    done = completed_keys(load_state())
    return [cond for cond in conds if (phase, model_name, cond) not in done]


def run_rental_wizard(*, multi_model: bool = False) -> None:
    banner("Parallel Multi-Model Rental Wizard (#30)" if multi_model else "Guided Rental Wizard (#30)")

    branch, commit, clean = git_status_info()
    if branch != "main" or not clean:
        print(yellow(f"Warning: local git is '{branch}' ({commit}), clean={clean}. Workflows always dispatch --ref main."))

    active = gh_active_runs()
    active_jobs = gh_active_job_count(active) if active else 0
    if active:
        print(cyan(f"Currently active GitHub Actions runs: {len(active)} (~{active_jobs}/{GITHUB_PRO_JOB_CAP} jobs)"))

    phase = pick_one(
        "1. Which scenario set?",
        [
            ("held-out", "Held-out (OFFICIAL, run first) — 24 scenarios × 5 repeats = 120 attempts/run"),
            ("development", "Development (comparison, run second) — 46 scenarios × 1 repeat = 46 attempts/run"),
            ("dry-run", "2-scenario Dry Run (dev) — 2 scenarios × 1 repeat = 2 attempts/run (~$0.20/model)"),
        ],
        default_idx=1,
    )
    scenario, default_repeat, scenarios_count = phase_defaults(phase)

    if multi_model:
        print(f"\n{bold('2. Models to run in parallel')} (1 RTX 3090 per model, staggered by {PARALLEL_STAGGER_SECONDS}s):")
        for m in MODELS:
            est = m.held_out_hours if phase == "held-out" else m.dev_hours
            print(f"   - {m.name:<12} slots={m.slots:<2} shards={m.shards} (bp={m.benchmark_parallel}, ap={m.agent_parallel})  est: {est}")
        raw_models = ask("Models (comma-separated)", ",".join(m.name for m in MODELS))
        selected_names = [x.strip() for x in raw_models.split(",") if x.strip()]
        invalid_m = [x for x in selected_names if x not in MODELS_BY_NAME]
        if not selected_names or invalid_m:
            print(red(f"Invalid model(s): {invalid_m}"))
            return
        selected_profiles = [MODELS_BY_NAME[n] for n in selected_names]
    else:
        model_name = pick_one(
            "2. Which model?",
            [
                (
                    m.name,
                    f"{m.name:<12}  slots={m.slots:<2} shards={m.shards} (bp={m.benchmark_parallel}, ap={m.agent_parallel})  "
                    f"est: {m.held_out_hours if phase == 'held-out' else m.dev_hours}",
                )
                for m in MODELS
            ],
            default_idx=1,
        )
        selected_profiles = [MODELS_BY_NAME[model_name]]

    needed_jobs = sum(p.shards for p in selected_profiles)
    if active_jobs + needed_jobs > GITHUB_PRO_JOB_CAP:
        print(
            red(
                f"\nWARNING: {active_jobs} active + {needed_jobs} shards = "
                f"{active_jobs + needed_jobs} > {GITHUB_PRO_JOB_CAP} (GitHub Pro cap)!"
            )
        )
        if not ask_yes_no("Continue anyway?", default=False):
            return

    mode = pick_one(
        "3. GPU lifecycle mode:",
        [
            ("reuse", "Reuse 1 RTX 3090 per model across all conditions (cheapest; auto-destroys on last run + failure cleanup)"),
            ("fresh", "Fresh RTX 3090 per condition (keep=false; ~+$0.05–$0.10 per extra run)"),
        ],
        default_idx=1,
    )

    default_conds = CONDITIONS
    print(f"\n{bold('4. Conditions to run')} (valid: {', '.join(ALL_CONDITIONS)}):")
    raw_conds = ask("Conditions", ",".join(default_conds))
    selected_conds = [x.strip() for x in raw_conds.split(",") if x.strip()]
    invalid_c = [x for x in selected_conds if x not in ALL_CONDITIONS]
    if not selected_conds or invalid_c:
        print(red(f"Invalid condition(s): {invalid_c}"))
        return

    skip_done = ask_yes_no("Skip conditions already marked verified/success in final-run-state.json?", default=True)

    repeat_str = ask("5. Repeat count per scenario", str(default_repeat))
    if not repeat_str.isdigit() or int(repeat_str) < 1:
        print(red("Repeat must be a positive integer."))
        return
    repeat = int(repeat_str)
    expected_attempts = scenarios_count * repeat

    keep_after = False
    existing_instance: int | None = None
    if mode == "reuse" and not multi_model:
        keep_after = ask_yes_no("Keep GPU running after last condition? (only for split repeats / follow-up run)", default=False)
        running = vast_instances()
        if running:
            print(yellow("\nRunning Vast.ai instances detected:"))
            for inst in running:
                print(f"  ID {inst.get('id')} | {inst.get('gpu_name')} | ${inst.get('dph_total', 0):.3f}/h | label={inst.get('label')}")
            raw_inst = ask("Reuse an existing instance ID? (blank to rent a new RTX 3090)", "")
            if raw_inst:
                if not raw_inst.isdigit():
                    print(red("Instance ID must be numeric."))
                    return
                existing_instance = int(raw_inst)

    plan: list[tuple[ModelProfile, list[str]]] = []
    for p in selected_profiles:
        conds = filter_pending_conditions(phase, p.name, selected_conds) if skip_done else list(selected_conds)
        if conds:
            plan.append((p, conds))
    if not plan:
        print(green("All selected model/condition pairs are already verified in final-run-state.json!"))
        return

    bal = vast_balance()
    bal_str = f"${bal:.2f}" if bal is not None else "unknown"
    banner("Confirm Paid Rental(s)")
    print(f"  Phase:       {bold(phase)} ({scenario}, repeat={repeat}, {expected_attempts} attempts/run)")
    print(f"  GPU cap:     {GPU_NAME} <= ${MAX_PRICE:.2f}/h | mode={mode} | shards={needed_jobs}/{GITHUB_PRO_JOB_CAP}")
    for p, conds in plan:
        print(f"  - {bold(p.name):<20} ({p.slots} slots, {p.shards} shards, bp={p.benchmark_parallel}, ap={p.agent_parallel}): {' -> '.join(conds)}")
    if existing_instance:
        print(f"  Reusing ID:  {existing_instance}")
    if keep_after:
        print(yellow("  Keep after:  YES (GPU will stay running after last condition!)"))
    print(f"  Vast credit: {bold(bal_str)}")
    print(dim("  Reminder: Do NOT inspect scores until all #30 runs are finished."))

    if ask("\nType 'yes' to launch this paid rental") != "yes":
        print(yellow("Cancelled. Nothing was launched."))
        return

    if args.instance is not None and len(plan) > 1:
        raise SystemExit("--instance can only be used with a single model.")

    stop_event = threading.Event()

    def handle_signal(_signum: int, _frame: Any) -> None:
        stop_event.set()

    prev_sigterm = signal.signal(signal.SIGTERM, handle_signal)
    try:
        if len(plan) == 1:
            p, conds = plan[0]
            execute_model_chain(
                phase=phase,
                scenario=scenario,
                profile=p,
                selected_conds=conds,
                repeat=repeat,
                expected_attempts=expected_attempts,
                mode=mode,
                existing_instance=existing_instance,
                keep_after=keep_after,
                interactive=True,
                stop_event=stop_event,
            )
        else:
            threads: list[threading.Thread] = []
            for idx, (p, conds) in enumerate(plan):
                t = threading.Thread(
                    target=execute_model_chain,
                    kwargs=dict(
                        phase=phase,
                        scenario=scenario,
                        profile=p,
                        selected_conds=conds,
                        repeat=repeat,
                        expected_attempts=expected_attempts,
                        mode=mode,
                        existing_instance=None,
                        keep_after=False,
                        interactive=False,
                        start_delay=idx * PARALLEL_STAGGER_SECONDS,
                        stop_event=stop_event,
                    ),
                    name=f"worker-{p.name}",
                )
                t.start()
                threads.append(t)
            try:
                while any(t.is_alive() for t in threads):
                    time.sleep(1)
            except KeyboardInterrupt:
                log_line(red("[main]"), red("Ctrl-C received — signalling all model workers to cancel & destroy GPUs..."))
                stop_event.set()
            for t in threads:
                t.join()
    finally:
        signal.signal(signal.SIGTERM, prev_sigterm)
        bal_end = vast_balance()
        if bal_end is not None:
            col = green if bal_end >= BUDGET_GATE_USD else (yellow if bal_end >= 3.0 else red)
            print(col(f"\nCurrent Vast.ai balance: ${bal_end:.4f}"))
        rem = vast_instances()
        if not rem:
            print(green("Active Vast.ai instances: 0 (no GPU billing)."))
        else:
            print(red(f"WARNING: {len(rem)} Vast.ai instance(s) STILL running on your account!"))
            for i in rem:
                print(f"  ID {i.get('id')} | {i.get('gpu_name')} | ${i.get('dph_total', 0):.3f}/h | label={i.get('label')}")


# ---------------------------------------------------------------------------
# Status / Progress / Past download / Emergency stop
# ---------------------------------------------------------------------------


def show_preflight() -> None:
    banner("Pre-flight Check (free)")
    branch, commit, clean = git_status_info()
    print(f"Git:        branch={bold(branch)} commit={commit} clean={green('yes') if clean else yellow('no')}")

    bal = vast_balance()
    if bal is None:
        print(red("Vast.ai:    Could not read balance (check ~/.config/vastai/vast_api_key)"))
    else:
        col = green if bal >= BUDGET_GATE_USD else (yellow if bal >= 3.0 else red)
        print(f"Vast.ai:    balance = {col(f'${bal:.4f}')} (empty-index RAG gate = ${BUDGET_GATE_USD:.2f})")

    insts = vast_instances()
    if not insts:
        print(f"Instances:  {green('0 running')}")
    else:
        total_dph = sum(float(i.get("dph_total") or 0) for i in insts)
        print(red(f"Instances:  {len(insts)} RUNNING (${total_dph:.3f}/h total!)"))
        for i in insts:
            print(
                f"            - ID {i.get('id')} | {i.get('gpu_name')} | "
                f"status={i.get('actual_status')} | ${i.get('dph_total', 0):.3f}/h | label={i.get('label')}"
            )

    active = gh_active_runs()
    if not active:
        print(f"GH Actions: {green('0 active benchmark runs')} (0/{GITHUB_PRO_JOB_CAP} Pro jobs)")
    else:
        jobs = gh_active_job_count(active)
        print(cyan(f"GH Actions: {len(active)} active run(s), ~{jobs}/{GITHUB_PRO_JOB_CAP} jobs in use"))
        for r in active:
            print(f"            - #{r['databaseId']} [{r['status']}] {r['displayTitle']}")

    print(f"\nCheapest {GPU_NAME} offers <= ${MAX_PRICE:.2f}/h (non-CN, <= $0.02/GB):")
    print(vast_offers())


def show_progress() -> None:
    banner("Rental Progress & #30 Run Log")
    state = load_state()
    done = completed_keys(state)
    for phase, title in [("held-out", "Held-out (repeat=5, 120/run)"), ("development", "Development (repeat=1, 46/run)")]:
        print(f"\n{bold(title)}")
        for m in MODELS:
            marks = [
                green(f"✓ {cond}") if (phase, m.name, cond) in done else dim(f"· {cond}")
                for cond in CONDITIONS
            ]
            print(f"  {m.name:<12}  " + "  ".join(marks))

    runs = state.get("runs", [])
    print(f"\nTotal logged runs in {STATE_FILE.relative_to(REPO_ROOT)}: {len(runs)}")
    if runs and ask_yes_no("Print copy-pasteable Markdown table for GitHub #30?", default=False):
        print("\n| Phase | Model | Condition | Run ID | Status | Attempts | Errors | Min | Balance |")
        print("| --- | --- | --- | ---: | --- | --- | ---: | ---: | --- |")
        for r in runs:
            att = f"{r.get('attempts_recorded')}/{r.get('expected_attempts')}"
            bal = f"${r['balance_after']:.2f}" if r.get("balance_after") is not None else "—"
            print(
                f"| {r.get('phase')} | `{r.get('model')}` | `{r.get('condition')}` | "
                f"{r.get('run_id')} | {r.get('status')} | {att} | {r.get('error_count', '—')} | "
                f"{r.get('elapsed_min', '—')} | {bal} |"
            )


def download_past_run() -> None:
    banner("Download & Verify Past Run (score-blind)")
    raw_id = ask("GitHub Actions run ID")
    if not raw_id.isdigit():
        print(red("Run ID must be numeric."))
        return
    phase = pick_one("Phase folder:", [("held-out", "held-out"), ("development", "development"), ("dry-run", "dry-run")])
    model = pick_one("Model:", [(m.name, m.name) for m in MODELS])
    cond = pick_one("Condition:", [(x, x) for x in ALL_CONDITIONS])
    exp = 120 if phase == "held-out" else (46 if phase == "development" else 2)
    download_and_verify(int(raw_id), phase, model, cond, exp)


def emergency_stop() -> None:
    banner("EMERGENCY STOP — Destroy Vast.ai Instances & Cancel Runs")
    insts = vast_instances()
    active = gh_active_runs()

    if not insts and not active:
        print(green("All clear! 0 running Vast.ai instances and 0 active GitHub Actions runs."))
        return

    if insts:
        print(red(f"Running Vast.ai instances ({len(insts)}):"))
        for i in insts:
            print(
                f"  ID {bold(str(i.get('id')))} | {i.get('gpu_name')} | "
                f"${i.get('dph_total', 0):.3f}/h | status={i.get('actual_status')} | label={i.get('label')}"
            )
    else:
        print(green("0 running Vast.ai instances."))

    if active:
        print(yellow(f"\nActive GitHub Actions runs ({len(active)}):"))
        for r in active:
            print(f"  Run {bold(str(r['databaseId']))} [{r['status']}] {r['displayTitle']}")
    else:
        print(green("0 active GitHub Actions runs."))

    action = pick_one(
        "\nWhat do you want to stop?",
        [
            ("all", "DESTROY ALL Vast.ai instances AND cancel all active GitHub Actions runs"),
            ("one_inst", "Destroy one specific Vast.ai instance ID"),
            ("one_run", "Cancel one specific GitHub Actions run ID"),
            ("back", "Back to menu"),
        ],
        default_idx=4,
    )
    if action == "all":
        if ask("Type 'DESTROY' to confirm destroying ALL instances and cancelling ALL runs") == "DESTROY":
            for r in active:
                gh_cancel_run(int(r["databaseId"]))
            for i in insts:
                vast_destroy(int(i["id"]))
    elif action == "one_inst":
        raw = ask("Instance ID to destroy")
        if raw.isdigit() and ask_yes_no(f"Destroy instance {raw}?", default=True):
            vast_destroy(int(raw))
    elif action == "one_run":
        raw = ask("GitHub Actions run ID to cancel")
        if raw.isdigit() and ask_yes_no(f"Cancel run {raw}?", default=True):
            gh_cancel_run(int(raw))


def print_header() -> None:
    bal = vast_balance()
    insts = vast_instances()
    active = gh_active_runs()
    bal_str = (
        (green if bal >= BUDGET_GATE_USD else (yellow if bal >= 3.0 else red))(f"${bal:.2f}")
        if bal is not None
        else yellow("unknown")
    )
    inst_str = (
        green("0 running")
        if not insts
        else red(f"{len(insts)} RUNNING (${sum(float(i.get('dph_total') or 0) for i in insts):.3f}/h)")
    )
    act_str = green("0 active") if not active else cyan(f"{len(active)} active")

    banner("Final Benchmark Orchestrator (#30 · Vast.ai RTX 3090)")
    print(f"  Vast.ai balance: {bal_str}   |   GPUs: {inst_str}   |   GH runs: {act_str}")


def run_batch_cli(args: argparse.Namespace) -> None:
    """Non-interactive launcher for tmux (requires explicit --yes confirmation)."""
    phase = args.phase
    scenario, default_repeat, scenarios_count = phase_defaults(phase)
    repeat = args.repeat if args.repeat is not None else default_repeat
    expected_attempts = scenarios_count * repeat

    model_names = [m.name for m in MODELS] if args.models == "all" else [x.strip() for x in args.models.split(",") if x.strip()]
    invalid_m = [x for x in model_names if x not in MODELS_BY_NAME]
    if not model_names or invalid_m:
        raise SystemExit(f"Invalid --models: {invalid_m}")
    selected_profiles = [MODELS_BY_NAME[n] for n in model_names]

    selected_conds = CONDITIONS if args.conditions == "all" else [x.strip() for x in args.conditions.split(",") if x.strip()]
    invalid_c = [x for x in selected_conds if x not in ALL_CONDITIONS]
    if not selected_conds or invalid_c:
        raise SystemExit(f"Invalid --conditions: {invalid_c}")

    plan: list[tuple[ModelProfile, list[str]]] = []
    for p in selected_profiles:
        conds = filter_pending_conditions(phase, p.name, selected_conds) if not args.no_skip_done else list(selected_conds)
        if conds:
            plan.append((p, conds))
    if not plan:
        print(green("All selected model/condition pairs are already verified in final-run-state.json!"))
        return

    needed_jobs = sum(p.concurrency_for(phase)[1] for p, _ in plan)
    bal = vast_balance()
    bal_str = f"${bal:.2f}" if bal is not None else "unknown"
    banner(f"Batch Rental Plan ({phase})")
    print(f"  Phase:       {bold(phase)} ({scenario}, repeat={repeat}, {expected_attempts} attempts/run)")
    print(f"  GPU cap:     {GPU_NAME} <= ${MAX_PRICE:.2f}/h | mode=reuse | shards={needed_jobs}/{GITHUB_PRO_JOB_CAP}")
    for p, conds in plan:
        s_slots, s_shards, s_bp, s_ap = p.concurrency_for(phase)
        print(f"  - {bold(p.name):<20} ({s_slots} slots, {s_shards} shards, bp={s_bp}, ap={s_ap}): {' -> '.join(conds)}")
    print(f"  Vast credit: {bold(bal_str)}")

    if not args.yes:
        if ask("\nType 'yes' to launch this paid rental") != "yes":
            print(yellow("Cancelled. Nothing was launched."))
            return

    if args.instance is not None and len(plan) > 1:
        raise SystemExit("--instance can only be used with a single model.")

    stop_event = threading.Event()

    def handle_signal(_signum: int, _frame: Any) -> None:
        stop_event.set()

    prev_sigterm = signal.signal(signal.SIGTERM, handle_signal)
    try:
        threads: list[threading.Thread] = []
        for idx, (p, conds) in enumerate(plan):
            t = threading.Thread(
                target=execute_model_chain,
                kwargs=dict(
                    phase=phase,
                    scenario=scenario,
                    profile=p,
                    selected_conds=conds,
                    repeat=repeat,
                    expected_attempts=expected_attempts,
                    mode="reuse",
                    existing_instance=args.instance,
                    keep_after=args.keep_after,
                    interactive=False,
                    start_delay=idx * PARALLEL_STAGGER_SECONDS if len(plan) > 1 else 0,
                    stop_event=stop_event,
                ),
                name=f"worker-{p.name}",
            )
            t.start()
            threads.append(t)
        try:
            while any(t.is_alive() for t in threads):
                time.sleep(1)
        except KeyboardInterrupt:
            log_line(red("[main]"), red("Ctrl-C received — signalling all model workers to cancel & destroy GPUs..."))
            stop_event.set()
        for t in threads:
            t.join()
    finally:
        signal.signal(signal.SIGTERM, prev_sigterm)
        bal_end = vast_balance()
        if bal_end is not None:
            log_line(cyan("[main]"), f"Final Vast.ai balance: ${bal_end:.4f}")
        rem = vast_instances()
        if not rem:
            log_line(green("[main]"), green("Active Vast.ai instances: 0 (no GPU billing)."))
        else:
            log_line(red("[main]"), red(f"WARNING: {len(rem)} Vast.ai instance(s) STILL running!"))


def show_summary_snapshot() -> None:
    """Compact score-blind snapshot for periodic monitoring."""
    bal = vast_balance()
    insts = vast_instances()
    active = gh_active_runs()
    state = load_state()
    done = completed_keys(state)
    print(f"TIME_UTC:   {dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}")
    print(f"BALANCE:    ${bal:.4f}" if bal is not None else "BALANCE:    unknown")
    print(f"VAST_GPUS:  {len(insts)}")
    for i in insts:
        print(
            f"  - ID {i.get('id')} | {i.get('gpu_name')} | ${i.get('dph_total', 0):.3f}/h | "
            f"status={i.get('actual_status')} | label={i.get('label')}"
        )
    print(f"GH_ACTIVE:  {len(active)}")
    for r in active:
        rid = r["databaseId"]
        try:
            jobs = json.loads(run_cmd(["gh", "run", "view", str(rid), "--json", "jobs"]).stdout).get("jobs", [])
            shards = [j for j in jobs if "Shard " in (j.get("name") or "")]
            sdone = sum(1 for j in shards if j.get("status") == "completed")
            sfail = sum(1 for j in shards if j.get("conclusion") == "failure")
            jstr = f"shards {sdone}/{len(shards)} (fail {sfail})" if shards else ", ".join(j.get("name", "") for j in jobs if j.get("status") == "in_progress")
        except Exception:
            jstr = "?"
        print(f"  - #{rid} [{r.get('status')}] {r.get('displayTitle')} | {jstr}")
    print("COMPLETED (verified):")
    for phase in ("held-out", "development"):
        rows = []
        for m in MODELS:
            n_done = sum(1 for cond in CONDITIONS if (phase, m.name, cond) in done)
            extra = "+empty" if (phase == "development" and (phase, m.name, "empty-rag") in done) else ""
            rows.append(f"{m.name}={n_done}/6{extra}")
        print(f"  {phase:12s} " + "  ".join(rows))
    recent = state.get("runs", [])[-6:]
    if recent:
        print("RECENT_LOGGED_RUNS:")
        for r in recent:
            print(
                f"  - {r.get('phase')} {r.get('model')} {r.get('condition')} run={r.get('run_id')} "
                f"status={r.get('status')} att={r.get('attempts_recorded')}/{r.get('expected_attempts')} "
                f"err={r.get('error_count')} min={r.get('elapsed_min')}"
            )


def sync_verified_runs(*, quiet: bool = False) -> list[Path]:
    """Copy verified runs into docs/research/final-evaluation/raw/<phase>/<model>/<agent>/."""
    state = load_state()
    synced: list[Path] = []
    # Keep the latest verified record per (phase, model, condition).
    latest: dict[tuple[str, str, str], dict[str, Any]] = {}
    for rec in state.get("runs", []):
        if (
            rec.get("status") == "success"
            and rec.get("verified")
            and rec.get("phase") in ("held-out", "development")
            and rec.get("artifact_dir")
        ):
            key = (rec["phase"], rec["model"], rec["condition"])
            latest[key] = rec

    for (phase, model, cond), rec in sorted(latest.items()):
        src = Path(rec["artifact_dir"])
        if not src.exists():
            continue
        dst = DOCS_RAW_ROOT / phase / model / cond
        dst.mkdir(parents=True, exist_ok=True)
        run_dirs = sorted(p for p in src.glob("run-*") if p.is_dir())
        changed = False
        for rdir in run_dirs:
            target_rdir = dst / rdir.name
            if not target_rdir.exists():
                shutil.copytree(rdir, target_rdir)
                changed = True
        srv = src / "server-vast.json"
        if srv.exists():
            target_srv = dst / "server-vast.json"
            if not target_srv.exists() or target_srv.stat().st_size != srv.stat().st_size:
                shutil.copy2(srv, target_srv)
                changed = True
        if changed:
            synced.append(dst)
            if not quiet:
                print(f"SYNCED: {phase}/{model}/{cond} -> {dst.relative_to(REPO_ROOT)}")
    if not quiet and not synced:
        print("SYNC: all verified runs already up to date in docs/research/final-evaluation/raw/")
    return synced


def main() -> None:
    parser = argparse.ArgumentParser(description="Orchestrator for the #30 final benchmark on Vast.ai RTX 3090.")
    parser.add_argument("--status", action="store_true", help="Run free pre-flight status check and exit.")
    parser.add_argument("--summary", action="store_true", help="Print compact monitoring snapshot and exit.")
    parser.add_argument("--sync", action="store_true", help="Sync verified runs into docs/research/final-evaluation/raw/.")
    parser.add_argument("--emergency-stop", action="store_true", help="Open emergency stop menu directly.")
    parser.add_argument("--run", action="store_true", help="Run non-interactive batch mode (for tmux).")
    parser.add_argument("--phase", choices=["held-out", "development", "dry-run"], default="held-out")
    parser.add_argument("--models", default="all", help="Comma-separated model names or 'all'.")
    parser.add_argument("--conditions", default="all", help="Comma-separated conditions or 'all'.")
    parser.add_argument("--repeat", type=int, default=None, help="Override repeat count per scenario.")
    parser.add_argument("--no-skip-done", action="store_true", help="Do not skip already-verified conditions.")
    parser.add_argument("--instance", type=int, default=None, help="Reuse an existing running Vast.ai instance ID (single model).")
    parser.add_argument("--keep-after", action="store_true", help="Keep GPU alive after the last condition.")
    parser.add_argument("--yes", action="store_true", help="Skip interactive confirmation prompt.")
    args = parser.parse_args()

    if args.status:
        show_preflight()
        return
    if args.sync:
        sync_verified_runs(quiet=False)
        return
    if args.summary:
        show_summary_snapshot()
        return
    if args.emergency_stop:
        emergency_stop()
        return
    if args.run:
        run_batch_cli(args)
        return

    while True:
        print_header()
        print(
            "\n"
            "  [1] Pre-flight check (balance, running GPUs, GH runs, cheapest RTX 3090 offers)\n"
            "  [2] Run 1 model (guided 6-condition chain with auto-cleanup & resume)\n"
            "  [3] Run multiple / all 4 models in parallel (1 reused RTX 3090 each, staggered start)\n"
            "  [4] View rental progress & export #30 run log\n"
            "  [5] Download & verify artifacts from a past run (score-blind)\n"
            f"  [6] {red('EMERGENCY STOP — destroy Vast.ai GPUs / cancel GH runs')}\n"
            "  [0] Quit\n"
        )
        choice = ask("Choose an option", "1")
        if choice == "1":
            show_preflight()
        elif choice == "2":
            run_rental_wizard(multi_model=False)
        elif choice == "3":
            run_rental_wizard(multi_model=True)
        elif choice == "4":
            show_progress()
        elif choice == "5":
            download_past_run()
        elif choice == "6":
            emergency_stop()
        elif choice == "0":
            live = vast_instances()
            if live:
                print(red(f"\nHOLD ON! You still have {len(live)} Vast.ai instance(s) running!"))
                for i in live:
                    print(f"  ID {i.get('id')} | {i.get('gpu_name')} | ${i.get('dph_total', 0):.3f}/h")
                if ask_yes_no("Open Emergency Stop before quitting?", default=True):
                    emergency_stop()
                    continue
            print("Bye!")
            return
        else:
            print(red("Unknown option."))
        input(dim("\nPress Enter to return to menu..."))


if __name__ == "__main__":
    main()
