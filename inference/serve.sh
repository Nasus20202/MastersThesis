#!/usr/bin/env bash

# Starts the benchmark's llama.cpp servers on a rented GPU, inside the pinned
# llama.cpp image, the way a local run does (inference/docker-compose.yaml) plus
# a Bearer key. Shared by the providers: Vast starts `all` on one machine, Modal
# `chat` and `embedding` in separate containers. Does not return.
#
#   serve.sh chat|embedding|all
#
# Run from a checkout's inference/ folder, with the models already in /models
# (python -m inference.models --models-dir /models). Chat is the router on
# 8080, embedding the embedding server on 8081.
#
# Environment: PROFILES (comma-separated model profiles), LLAMA_API_KEY,
# LLAMA_PARALLEL (slots per model), LLAMA_MODELS_MAX (models loaded at once).

set -euo pipefail

role=${1:?chat, embedding or all}
: "${PROFILES:?}" "${LLAMA_API_KEY:?}" "${LLAMA_PARALLEL:?}" "${LLAMA_MODELS_MAX:?}"
profiles=${PROFILES//,/ }
# The image's llama-server finds its libraries only when started from /app.
export LD_LIBRARY_PATH="/app${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

log() { echo "[serve $(date -u +%H:%M:%S)] $*"; }

load_settings() {
  set -a
  # shellcheck source=/dev/null
  source "$1"
  set +a
}

# The local server's settings. The slot count and the model limit come from
# the environment instead, so they are kept over config.env's.
slots=$LLAMA_PARALLEL models_max=$LLAMA_MODELS_MAX
load_settings ../benchmark/config.env
load_settings ../benchmark/retrieval.env
LLAMA_PARALLEL=$slots LLAMA_MODELS_MAX=$models_max

ssl_args=()
if [[ -n "${LLAMA_SSL_KEY_FILE:-}" || -n "${LLAMA_SSL_CERT_FILE:-}" ]]; then
  : "${LLAMA_SSL_KEY_FILE:?}" "${LLAMA_SSL_CERT_FILE:?}"
  ssl_args=(--ssl-key-file "$LLAMA_SSL_KEY_FILE" --ssl-cert-file "$LLAMA_SSL_CERT_FILE")
fi

# A local run sets the drafted tokens per step from the profile when it starts
# its one model; the router loads several, so each gets its own preset line.
set_draft_tokens() {
  for profile in $profiles; do
    local name n_max
    name=$(sed -n 's/^LLAMA_MODEL_NAME=//p' "../benchmark/model-profiles/$profile.env")
    n_max=$(sed -n 's/^LLAMA_SPEC_DRAFT_N_MAX=//p' "../benchmark/model-profiles/$profile.env")
    n_max=${n_max:-$LLAMA_SPEC_DRAFT_N_MAX}
    if grep -q "^\[$name\]" models-preset.ini; then
      sed -i "/^\[$name\]/a spec-draft-n-max = $n_max" models-preset.ini
    else
      printf '\n[%s]\nspec-draft-n-max = %s\n' "$name" "$n_max" >>models-preset.ini
    fi
  done
}

start_embedding() {
  log "starting the embedding server on 8081"
  /app/llama-server \
    --model "/models/embedding/$EMBEDDING_MODEL_FILE" \
    --alias "$EMBEDDING_MODEL_NAME" \
    --embeddings \
    --ctx-size "$EMBEDDING_CTX_SIZE" \
    --batch-size "$EMBEDDING_CTX_SIZE" \
    --ubatch-size "$EMBEDDING_CTX_SIZE" \
    --n-gpu-layers "$LLAMA_GPU_LAYERS" \
    --host 0.0.0.0 --port 8081 \
    --api-key "$LLAMA_API_KEY" \
    "${ssl_args[@]}" \
    --no-webui
}

start_chat() {
  log "starting the router on 8080: $PROFILES, $LLAMA_PARALLEL slots per model"
  /app/llama-server \
    --models-dir /models \
    --models-max "$LLAMA_MODELS_MAX" \
    --models-autoload \
    --models-preset "$PWD/models-preset.ini" \
    --spec-type "$LLAMA_SPEC_TYPE" \
    --host 0.0.0.0 --port 8080 \
    --api-key "$LLAMA_API_KEY" \
    "${ssl_args[@]}" \
    --kv-unified-per-slot "$LLAMA_KV_UNIFIED_PER_SLOT" \
    --parallel "$LLAMA_PARALLEL" \
    --flash-attn "$LLAMA_FLASH_ATTN" \
    --cache-type-k "$LLAMA_CACHE_TYPE_K" \
    --cache-type-v "$LLAMA_CACHE_TYPE_V" \
    --n-gpu-layers "$LLAMA_GPU_LAYERS" \
    --reasoning "$LLAMA_REASONING" \
    --reasoning-budget "$LLAMA_REASONING_BUDGET"
}

case "$role" in
chat)
  set_draft_tokens
  start_chat
  ;;
embedding) start_embedding ;;
all)
  set_draft_tokens
  start_embedding &
  start_chat
  ;;
*)
  sed -n '3,16p' "$0" >&2
  exit 2
  ;;
esac
