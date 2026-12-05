"""The Modal app that serves the benchmark's models: llama.cpp's router on a
GPU and the embedding server on CPU, each a Modal Server with its own HTTPS
URL, both behind the LLAMA_API_KEY Bearer key. Each container downloads its
models with inference.models into its own volume, kept for the next start,
and runs inference/serve.sh in the pinned llama.cpp image of a local run.

Deployed by `python -m inference.modal up`, which sets the INFERENCE_*
variables below before importing this module. Modal imports it again inside
each container, where the same values arrive through `env`; the image is
built only at deploy, from the local checkout.
"""

import os
import subprocess
import time
from pathlib import Path

import modal

from inference import llama
from inference.modal import failures_name

APP_NAME = os.environ["INFERENCE_APP"]
GPU = os.environ["INFERENCE_GPU"]  # Modal GPU type, e.g. "L4"
EMBEDDING_GPU = os.environ.get("INFERENCE_EMBEDDING_GPU") or None  # None: CPU
SETTINGS = {
    "PROFILES": os.environ["PROFILES"],
    "LLAMA_PARALLEL": os.environ["LLAMA_PARALLEL"],
    "LLAMA_MODELS_MAX": os.environ["LLAMA_MODELS_MAX"],
}
# Model downloads into an empty volume take most of a first start.
START_TIMEOUT_SECONDS = 30 * 60
# An idle container stops after this, so a run whose stop step never ran is
# billed for at most 20 more minutes. Modal allows at most 20.
IDLE_SECONDS = 20 * 60

REPOSITORY = Path("/repository")
LOCAL_ROOT = Path(os.environ.get("INFERENCE_REPOSITORY_ROOT", "/nonexistent"))


def llama_image(tag: str) -> modal.Image:
    """The llama.cpp image with the locked inference environment and the files
    serve.sh and inference.models read. Modal runs its own Python beside
    llama.cpp, and the image's entrypoint is serve.sh's job."""
    image = (
        modal.Image.from_registry(tag, add_python="3.14")
        .entrypoint([])
        .uv_sync(str(LOCAL_ROOT / "inference"), uv_version=os.environ["INFERENCE_UV_VERSION"])
    )
    # Copied, not mounted: serve.sh edits the preset. Modal refuses a copy
    # after a mount, so the copies come first.
    for file in ["inference/serve.sh", "inference/models-preset.ini"]:
        image = image.add_local_file(LOCAL_ROOT / file, str(REPOSITORY / file), copy=True)
    image = image.add_local_python_source("inference")
    for file in ["benchmark/config.env", "benchmark/retrieval.env"]:
        image = image.add_local_file(LOCAL_ROOT / file, str(REPOSITORY / file))
    return image.add_local_dir(
        LOCAL_ROOT / "benchmark/model-profiles", str(REPOSITORY / "benchmark/model-profiles")
    )


app = modal.App(APP_NAME)
keys = modal.Secret.from_dict(
    {"LLAMA_API_KEY": os.environ["LLAMA_API_KEY"], "HF_TOKEN": os.environ.get("HF_TOKEN", "")}
)
model_volume = modal.Volume.from_name("benchmark-models", create_if_missing=True)
embedding_volume = modal.Volume.from_name("benchmark-embedding-model", create_if_missing=True)
# A container whose start fails writes why here, so that `up` stops the app at
# once instead of waiting while Modal restarts the container again and again.
failures = modal.Dict.from_name(failures_name(APP_NAME), create_if_missing=True)
environment = (
    SETTINGS
    | {"INFERENCE_REPOSITORY_ROOT": str(REPOSITORY), "INFERENCE_EMBEDDING_GPU": EMBEDDING_GPU or ""}
    | {
        key: os.environ[key]
        for key in [
            "INFERENCE_APP",
            "INFERENCE_GPU",
            "INFERENCE_CUDA_IMAGE",
            "INFERENCE_CPU_IMAGE",
            "INFERENCE_UV_VERSION",
        ]
    }
)


def serve(role: str, volume: modal.Volume, port: int) -> subprocess.Popen:
    """Downloads the role's models into the volume, keeps them for the next
    start, starts the server and waits until it answers. A failure is written
    to failures before it is raised."""
    try:
        return start_server(role, volume, port)
    except BaseException as error:
        failures.put(role, f"{type(error).__name__}: {error}")
        raise


def start_server(role: str, volume: modal.Volume, port: int) -> subprocess.Popen:
    from inference import models

    models.download_all(
        profiles=SETTINGS["PROFILES"].split(",") if role == "chat" else [],
        embedding=role == "embedding",
        repository=REPOSITORY,
        models=Path("/models"),
        token=os.environ.get("HF_TOKEN") or None,
    )
    volume.commit()
    # Through bash: a file copied into the image loses its execute bit.
    process = subprocess.Popen(["bash", "serve.sh", role], cwd=REPOSITORY / "inference")
    key = os.environ["LLAMA_API_KEY"]
    while not llama.healthy(f"http://127.0.0.1:{port}", key):
        if process.poll() is not None:
            raise RuntimeError(f"serve.sh {role} exited with code {process.returncode}")
        time.sleep(5)
    return process


# One container, so every agent shares the GPU's llama.cpp slots.
@app.server(
    image=llama_image(os.environ["INFERENCE_CUDA_IMAGE"]),
    gpu=GPU,
    volumes={"/models": model_volume},
    secrets=[keys],
    env=environment,
    port=8080,
    max_containers=1,
    startup_timeout=START_TIMEOUT_SECONDS,
    scaledown_window=IDLE_SECONDS,
    unauthenticated=True,  # llama.cpp checks the Bearer key
)
class Chat:
    @modal.enter()
    def start(self) -> None:
        self.process = serve("chat", model_volume, 8080)

    @modal.exit()
    def stop(self) -> None:
        self.process.terminate()


# EmbeddingGemma 300M embeds a query in milliseconds on two CPU cores; the
# retrieval index, built once per provider, needs a GPU.
@app.server(
    image=llama_image(
        os.environ["INFERENCE_CUDA_IMAGE" if EMBEDDING_GPU else "INFERENCE_CPU_IMAGE"]
    ),
    gpu=EMBEDDING_GPU,
    cpu=2.0,
    memory=4096,
    volumes={"/models": embedding_volume},
    secrets=[keys],
    env=environment,
    port=8081,
    max_containers=1,
    startup_timeout=START_TIMEOUT_SECONDS,
    scaledown_window=IDLE_SECONDS,
    unauthenticated=True,
)
class Embedding:
    @modal.enter()
    def start(self) -> None:
        self.process = serve("embedding", embedding_volume, 8081)

    @modal.exit()
    def stop(self) -> None:
        self.process.terminate()
