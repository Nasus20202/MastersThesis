"""Downloads the models the benchmark serves: each file from Hugging Face at
the revision its model profile pins, checked against the profile's SHA-256.

The folder layout is what llama.cpp's router and inference/models-preset.ini
expect, the same locally (inference/models), on Vast and on Modal:

  MODELS/<model file>                   the chat models
  MODELS/drafts/<drafter file name>     multi-token prediction drafters
  MODELS/adapters/<LLAMA_MODEL_NAME>.gguf  LoRA adapters, named after their profile
  MODELS/embedding/<model file>         the retrieval embedding model

Run it from inference/ as
`uv run python -m inference.models --profiles qwen35-9b[,...] [--embedding]`.
A file already in place with the right hash is kept. HF_TOKEN is optional:
every repository is public, and a token avoids anonymous rate limits.
"""

import argparse
import hashlib
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from huggingface_hub import hf_hub_download

from inference import llama

DEFAULT_MODELS = llama.REPOSITORY_ROOT / "inference/models"


@dataclass(frozen=True)
class Artifact:
    repository: str
    revision: str
    file: str  # path inside the repository
    sha256: str
    destination: Path


def read_env(path: Path) -> dict[str, str]:
    """The KEY=VALUE lines of a profile or settings file."""
    values = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            key, _, value = line.partition("=")
            values[key] = value
    return values


def profile_artifacts(repository: Path, profile: str, models: Path) -> list[Artifact]:
    """The chat model of a profile, with its drafter and adapter when it has them."""
    env = read_env(repository / f"benchmark/model-profiles/{profile}.env")
    artifacts = [
        Artifact(
            env["LLAMA_MODEL_REPOSITORY"],
            env["LLAMA_MODEL_REVISION"],
            env["LLAMA_MODEL_FILE"],
            env["LLAMA_MODEL_SHA256"],
            models / env["LLAMA_MODEL_FILE"],
        )
    ]
    if env.get("LLAMA_MODEL_DRAFT_REPOSITORY"):
        # Flattened, so the preset's path does not depend on the upstream folder.
        artifacts.append(
            Artifact(
                env["LLAMA_MODEL_DRAFT_REPOSITORY"],
                env["LLAMA_MODEL_DRAFT_REVISION"],
                env["LLAMA_MODEL_DRAFT_FILE"],
                env["LLAMA_MODEL_DRAFT_SHA256"],
                models / "drafts" / Path(env["LLAMA_MODEL_DRAFT_FILE"]).name,
            )
        )
    if env.get("LLAMA_ADAPTER_REPOSITORY"):
        # Every adapter repository holds the same file name; the preset refers
        # to the adapter by its profile's model name.
        artifacts.append(
            Artifact(
                env["LLAMA_ADAPTER_REPOSITORY"],
                env["LLAMA_ADAPTER_REVISION"],
                env["LLAMA_ADAPTER_FILE"],
                env["LLAMA_ADAPTER_SHA256"],
                models / "adapters" / f"{env['LLAMA_MODEL_NAME']}.gguf",
            )
        )
    return artifacts


def embedding_artifact(repository: Path, models: Path) -> Artifact:
    env = read_env(repository / "benchmark/retrieval.env")
    return Artifact(
        env["EMBEDDING_MODEL_REPOSITORY"],
        env["EMBEDDING_MODEL_REVISION"],
        env["EMBEDDING_MODEL_FILE"],
        env["EMBEDDING_MODEL_SHA256"],
        models / "embedding" / env["EMBEDDING_MODEL_FILE"],
    )


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while block := file.read(1 << 24):
            digest.update(block)
    return digest.hexdigest()


def download(artifact: Artifact, token: str | None) -> None:
    """Puts the file in place, verified; a file already there with the right
    hash is kept. A wrong hash stops the run and leaves nothing in place."""
    log = f"{artifact.repository}@{artifact.revision[:12]} {artifact.file}"
    if artifact.destination.exists() and sha256(artifact.destination) == artifact.sha256:
        print(f"[models] kept {log}: SHA-256 verified", flush=True)
        return
    print(f"[models] downloading {log} to {artifact.destination}", flush=True)
    artifact.destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=artifact.destination.parent) as staging:
        path = Path(
            hf_hub_download(
                repo_id=artifact.repository,
                filename=artifact.file,
                revision=artifact.revision,
                local_dir=staging,
                token=token,
            )
        )
        actual = sha256(path)
        if actual != artifact.sha256:
            raise ValueError(
                f"SHA-256 mismatch for {log}: expected {artifact.sha256}, got {actual}"
            )
        shutil.move(path, artifact.destination)
    print(f"[models] downloaded {log}: SHA-256 verified", flush=True)


def download_all(
    profiles: list[str], embedding: bool, repository: Path, models: Path, token: str | None
) -> None:
    artifacts = [a for profile in profiles for a in profile_artifacts(repository, profile, models)]
    if embedding:
        artifacts.append(embedding_artifact(repository, models))
    for artifact in artifacts:
        download(artifact, token)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m inference.models",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--profiles", default="", help="model profiles, comma-separated")
    parser.add_argument("--embedding", action="store_true", help="also the embedding model")
    parser.add_argument("--models-dir", type=Path, default=DEFAULT_MODELS)
    parser.add_argument(
        "--repository",
        type=Path,
        default=llama.REPOSITORY_ROOT,
        help="checkout holding benchmark/model-profiles and benchmark/retrieval.env",
    )
    args = parser.parse_args()
    profiles = [profile for profile in args.profiles.split(",") if profile]
    if not profiles and not args.embedding:
        parser.error("nothing to download: give --profiles, --embedding or both")
    token = os.environ.get("HF_TOKEN") or None
    download_all(profiles, args.embedding, args.repository, args.models_dir, token)


if __name__ == "__main__":
    main()
