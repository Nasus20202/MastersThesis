"""Training on Modal: one container and GPU per variant, all in parallel.

The local entrypoint refuses uncommitted changes, renders the attempts of a
manifest (``finetune.runs.prepare``) and uploads them to the results volume
under ``<run>/``. Each container gets this checkout's ``finetune`` package and
``config.yaml``, and trains one variant (``finetune.training.run``) into
``<run>/<variant>/``. GPU, memory, timeout and versions come from
``config.yaml``.

Every run costs money: start one only with the researcher's approval
(AGENTS.md). From ``finetune/``:

    uv run modal run --detach --name <manifest name> -m finetune.modal \
        --manifest manifests/<name>.yaml [--steps 30] [--gpu L40S]
    uv run modal volume get finetune-results <run> <dir>

With ``--results-dir DIR`` it also copies the whole run folder (provenance,
data, metrics, logs and adapters) into DIR when training ends. In GitHub
Actions the run id is a step output and the held-out losses go to the run
summary.
"""

import datetime
import json
import logging
import os
import sys
import tempfile
from pathlib import Path

import modal

from finetune import config, logs
from finetune.data import manifest as manifests
from finetune.runs import prepare
from finetune.runs.models import Variant

SETTINGS = config.CONFIG.modal
log = logging.getLogger(__name__)
REMOTE_CONFIG = "/root/config.yaml"
RESULTS = Path("/results")

image = (
    # The local interpreter's version, which uv takes from .python-version.
    modal.Image.debian_slim(
        python_version=f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    )
    # Triton (flash-linear-attention) compiles its launchers with gcc.
    .apt_install("build-essential")
    .uv_sync(str(config.PATH.parent), extras=["peft", "cuda"], uv_version=SETTINGS.uv)
    # Model weights and compiled Triton kernels persist on the cache volume,
    # so only the first run downloads and compiles them.
    .env({"HF_HOME": "/hf", "TRITON_CACHE_DIR": "/hf/triton", "FINETUNE_CONFIG": REMOTE_CONFIG})
    .add_local_file(config.PATH, REMOTE_CONFIG)
    .add_local_python_source("finetune")
)
app = modal.App(SETTINGS.app, image=image)
results = modal.Volume.from_name(SETTINGS.results_volume, create_if_missing=True)
hf_cache = modal.Volume.from_name(SETTINGS.cache_volume, create_if_missing=True)


@app.function(
    gpu=SETTINGS.gpu,
    cpu=SETTINGS.cpu,
    memory=SETTINGS.memory_mib,
    timeout=SETTINGS.timeout_minutes * 60,
    volumes={str(RESULTS): results, "/hf": hf_cache},
)
def train_variant(run_id: str, variant: str, steps: int | None) -> None:
    from finetune.training import run

    logs.setup()
    out = RESULTS / run_id
    try:
        job = prepare.job(Variant.parse(variant), out / "data", out / variant, steps)
        run.run(job, saved=results.commit)  # each epoch's adapter, in case of a cut-off
    finally:
        results.commit()  # the run's log and metrics, also after a failure


@app.local_entrypoint()
def main(
    manifest: str,
    gpu: str = SETTINGS.gpu,
    steps: int = 0,  # 0: the configured epochs
    results_dir: str = "",  # where to copy the run folder; empty: nowhere
) -> None:
    """Trains the manifest's variants on its data; the run folder carries its name."""
    run = manifests.read(Path(manifest))
    names = prepare.variant_names(run)
    parsed = [Variant.parse(name) for name in names]
    if prepare.provenance().uncommitted_changes:
        raise SystemExit("uncommitted changes; commit them so the run is traceable")
    started = datetime.datetime.now(datetime.UTC).strftime("%Y%m%d-%H%M%S")
    run_id = f"run-{started}-{Path(manifest).stem}"
    logs.setup()
    with tempfile.TemporaryDirectory() as tmp:
        session = prepare.prepare(Path(tmp), run, parsed, steps or None, gpu, run.rows)
        with results.batch_upload() as batch:
            batch.put_directory(tmp, f"/{run_id}")
    log.info(
        "%s: %s at %s on %s",
        run_id,
        ", ".join(names),
        session.provenance.commit[:12],
        gpu,
    )
    github_write("GITHUB_OUTPUT", f"run={run_id}\n")
    outcomes = train_variant.with_options(gpu=gpu).starmap(
        ((run_id, name, steps or None) for name in names), return_exceptions=True
    )
    failed = []
    for name, outcome in zip(names, outcomes, strict=True):
        if outcome is None:
            log.info("%s: ok", name)
        else:
            log.error("%s: %s", name, outcome)
            failed.append(name)
    log.info("download: uv run modal volume get %s %s <dir>", SETTINGS.results_volume, run_id)
    if results_dir:
        copy_run(run_id, Path(results_dir))
        github_write("GITHUB_STEP_SUMMARY", summary(run_id, names, Path(results_dir)))
    if failed:
        raise SystemExit(f"failed: {', '.join(failed)}")


def copy_run(run_id: str, out: Path) -> None:
    """Copies the run folder from the volume, as ``modal volume get`` would."""
    for entry in results.listdir(run_id, recursive=True):
        if entry.type != modal.volume.FileEntryType.FILE:
            continue
        target = out / entry.path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("wb") as fileobj:
            results.read_file_into_fileobj(entry.path, fileobj)


def summary(run_id: str, names: list[str], out: Path) -> str:
    """Markdown table of each variant's held-out loss without and with its adapter."""
    rows = [
        f"## Fine-tuning run `{run_id}`",
        "",
        "| Variant | Held-out loss | Training |",
        "|---|---|---|",
    ]
    for name in names:
        path = out / run_id / name / "metrics.json"
        if not path.exists():
            rows.append(f"| {name} | no metrics | |")
            continue
        metrics = json.loads(path.read_text())
        after = metrics.get("eval_after")
        if after:
            loss = f"{after['without_adapter']:.3f} → {after['with_adapter']:.3f}"
        else:
            loss = (
                f"not evaluated ({metrics.get('error') or metrics.get('train_error') or 'stopped'})"
            )
        seconds = metrics.get("train_seconds")
        rows.append(
            f"| {name} | {loss} | {seconds / 60:.0f} min |" if seconds else f"| {name} | {loss} | |"
        )
    return "\n".join(rows) + "\n"


def github_write(variable: str, text: str) -> None:
    """Appends to a GitHub Actions file (step outputs or summary); nothing elsewhere."""
    if path := os.environ.get(variable):
        with open(path, "a") as file:
            file.write(text)
