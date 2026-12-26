#!/usr/bin/env bash

# The entrypoint of a rented Vast.ai instance (python -m inference.vast up),
# inside the pinned llama.cpp image, which has curl but no Python:
#   1. fetch the repository at REPO_SHA and the uv release UV_VERSION,
#   2. download the models with the locked Python downloader (inference.models),
#   3. serve both models on this one GPU with inference/serve.sh.
# Environment: REPO_SHA, UV_VERSION, PROFILES and the variables of serve.sh;
# HF_TOKEN (optional) against Hugging Face rate limits.

set -euo pipefail

: "${REPO_SHA:?}" "${UV_VERSION:?}" "${PROFILES:?}"

log() { echo "[instance $(date -u +%H:%M:%S)] $*"; }

log "fetching the repository at $REPO_SHA"
mkdir -p /repository
curl -fsSL --retry 5 "https://codeload.github.com/Nasus20202/MastersThesis/tar.gz/$REPO_SHA" |
  tar -xz -C /repository --strip-components 1

log "fetching uv $UV_VERSION"
uv_archive=uv-x86_64-unknown-linux-gnu.tar.gz
uv_release="https://github.com/astral-sh/uv/releases/download/$UV_VERSION"
curl -fsSL --retry 5 -o "/tmp/$uv_archive" "$uv_release/$uv_archive"
curl -fsSL --retry 5 -o "/tmp/$uv_archive.sha256" "$uv_release/$uv_archive.sha256"
(cd /tmp && sha256sum --check --quiet "$uv_archive.sha256")
tar -xzf "/tmp/$uv_archive" -C /usr/local/bin --strip-components 1

cd /repository/inference
uv run --locked python -m inference.models --profiles "$PROFILES" --embedding --models-dir /models
exec bash ./serve.sh all
