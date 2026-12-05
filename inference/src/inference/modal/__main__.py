"""Serves the benchmark's models on Modal, paid per second.
Run it from inference/ as `uv run python -m inference.modal COMMAND`.

  up --gpu L4 --profiles P[,P] --app NAME   deploy the app and wait until both servers answer
     [--embedding-gpu T4]                    the embedding server on a GPU instead of 2 CPU cores
  down --app NAME                           stop the app and its containers

up prints LLAMA_BASE_URL, EMBEDDING_BASE_URL and MODAL_APP as KEY=VALUE lines
and writes the server's provenance to --server-json. In GitHub Actions they are
also step outputs, and each command adds to the run summary. An idle
container stops by itself after 20 minutes, so a missed down costs little.

Environment: Modal's token (MODAL_TOKEN_ID and MODAL_TOKEN_SECRET, or
~/.modal.toml); for up also LLAMA_API_KEY (the servers' Bearer key), and
HF_TOKEN against Hugging Face rate limits (optional).
"""

import argparse
import json
import os
import signal
import sys
import time
from dataclasses import asdict, dataclass

import modal

from inference import github, llama
from inference.modal import failures_name

START_TIMEOUT_SECONDS = 35 * 60
POLL_SECONDS = 15


@dataclass(frozen=True)
class Settings:
    app: str  # Modal app name, to stop it again
    gpu: str  # Modal GPU type of the chat server
    profiles: str  # comma-separated model profiles of benchmark/model-profiles
    slots: int  # agents served at once per model (llama.cpp --parallel)
    models_max: int  # models loaded at once (llama.cpp --models-max)
    # Empty: 2 CPU cores, enough for queries. A GPU builds the retrieval index,
    # about 80-140 min on the CPU, in minutes.
    embedding_gpu: str = ""


def log(message: str) -> None:
    llama.log("modal", message)


def main() -> None:
    # A cancelled workflow sends SIGTERM: exit through the cleanup of up.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    args = parse_args()
    if args.command == "up":
        settings = Settings(
            args.app, args.gpu, args.profiles, args.slots, args.models_max, args.embedding_gpu
        )
        up(settings, args.server_json)
    elif args.command == "down":
        github.add_summary(f"## Modal server stopped\n\n{down(args.app)}")


def up(settings: Settings, server_json: str) -> None:
    llama_api_key = os.environ["LLAMA_API_KEY"]
    # The app module reads its settings from the environment, here and in its containers.
    os.environ.update(
        {
            "INFERENCE_APP": settings.app,
            "INFERENCE_GPU": settings.gpu,
            "INFERENCE_EMBEDDING_GPU": settings.embedding_gpu,
            "INFERENCE_CUDA_IMAGE": llama.image("cuda"),
            "INFERENCE_CPU_IMAGE": llama.image("cpu"),
            "INFERENCE_REPOSITORY_ROOT": str(llama.REPOSITORY_ROOT),
            "INFERENCE_UV_VERSION": llama.uv_version(),
            "PROFILES": settings.profiles,
            "LLAMA_PARALLEL": str(settings.slots),
            "LLAMA_MODELS_MAX": str(settings.models_max),
        }
    )
    from inference.modal.app import app

    log(
        f"deploying {settings.app}: chat on {settings.gpu}, embedding on {embedding_host(settings)}"
    )
    log(f"profiles {settings.profiles}, {settings.slots} slots per model")
    started = time.monotonic()
    try:
        with modal.enable_output():
            app.deploy()
        chat = modal.Server.from_name(settings.app, "Chat").get_url()
        embedding = modal.Server.from_name(settings.app, "Embedding").get_url()
        log(f"deployed: chat {chat}, embedding {embedding}")
        log("waiting for the containers, the model downloads and the servers")
        wait_until_serving(chat, embedding, llama_api_key, started, settings.app)
        log("loading each model once")
        llama.load_models(chat, llama_api_key, settings.profiles)
    except BaseException:
        log(f"start failed after {(time.monotonic() - started) / 60:.0f} min")
        down(settings.app)
        github.add_summary(
            "## Modal server\n\n"
            "The server did not start and the app was stopped; the job log shows why."
        )
        raise
    log(f"serving after {(time.monotonic() - started) / 60:.0f} min")

    outputs = {"LLAMA_BASE_URL": chat, "EMBEDDING_BASE_URL": embedding, "MODAL_APP": settings.app}
    record = {
        "provider": "modal",
        "image": llama.image("cuda"),
        "embedding_image": llama.image("cuda" if settings.embedding_gpu else "cpu"),
        "build": llama.build(chat, llama_api_key),
        "settings": asdict(settings),
    }
    with open(server_json, "w") as file:
        json.dump(record, file, indent=2)
    github.set_outputs(outputs)
    github.add_summary(
        github.table(
            "Modal server",
            [
                ("App", settings.app),
                ("GPU", f"{settings.gpu} (chat); {embedding_host(settings)} (embedding)"),
                ("Image", f"`{record['image']}`"),
                ("llama.cpp", record["build"]),
                ("Profiles", f"{settings.profiles}, {settings.slots} slots each"),
                ("Start-up", f"{(time.monotonic() - started) / 60:.0f} min"),
            ],
        )
    )
    for key, value in outputs.items():
        print(f"{key}={value}")


def embedding_host(settings: Settings) -> str:
    return settings.embedding_gpu or "2 CPU cores"


def wait_until_serving(
    chat: str, embedding: str, llama_api_key: str, started: float, app_name: str
) -> None:
    """Waits until both servers answer /health. The requests themselves make
    Modal start the containers; it answers 503 until they are ready. Fails as
    soon as a container reports a failed start, which Modal would retry."""
    failures = modal.Dict.from_name(failures_name(app_name), create_if_missing=True)
    next_report = time.monotonic() + 120
    while not (llama.healthy(chat, llama_api_key) and llama.healthy(embedding, llama_api_key)):
        if reported := dict(failures.items()):
            raise RuntimeError(f"a container failed to start: {reported}")
        elapsed = time.monotonic() - started
        if elapsed > START_TIMEOUT_SECONDS:
            minutes = START_TIMEOUT_SECONDS // 60
            raise TimeoutError(f"the servers did not answer within {minutes} min")
        if time.monotonic() >= next_report:
            log(f"still starting after {elapsed / 60:.0f} min (the Modal dashboard shows the logs)")
            next_report = time.monotonic() + 120
        time.sleep(POLL_SECONDS)


def down(app_name: str) -> str:
    """Stops the app; its containers end and nothing more is billed."""
    try:
        modal.Dict.objects.delete(failures_name(app_name))
    except modal.exception.NotFoundError:
        pass
    try:
        modal.App.lookup(app_name).stop()
    except modal.exception.NotFoundError:
        message = f"no app {app_name}"
    else:
        message = f"stopped app {app_name}; its usage is on the Modal dashboard"
    log(message)
    return message


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m inference.modal",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True)

    up = commands.add_parser("up", help="deploy the app and wait until both servers answer")
    up.add_argument("--gpu", required=True, help='Modal GPU type of the chat server, e.g. "L4"')
    up.add_argument("--profiles", required=True, help="model profiles, comma-separated")
    up.add_argument("--slots", type=int, default=8, help="agents served at once per model")
    up.add_argument("--models-max", type=int, default=1, help="models loaded at once")
    up.add_argument(
        "--embedding-gpu", default="", help="Modal GPU type of the embedding server; empty: CPU"
    )
    up.add_argument("--app", default="benchmark-inference", help="Modal app name, for down")
    up.add_argument("--server-json", default="modal-server.json", help="provenance file")

    down = commands.add_parser("down", help="stop the app and its containers")
    down.add_argument("--app", default="benchmark-inference", help="Modal app name")
    return parser.parse_args()


if __name__ == "__main__":
    main()
