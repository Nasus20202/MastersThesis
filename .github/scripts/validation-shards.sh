#!/usr/bin/env bash

# Prints the benchmark validation shards as a JSON array of {name, path}.
# A shard is one area directory of the development set (benchmark/scenarios)
# or of the held-out set (benchmark/scenarios-held-out, names prefixed
# "held-out-") that holds scenarios with a validation manifest. The path is
# relative to benchmark/.

set -euo pipefail

script_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
repository_root=$(CDPATH= cd -- "$script_dir/../.." && pwd)
cd "$repository_root"

shards() {
  local root=$1 prefix=$2
  find "benchmark/$root" -name 'validation.y*ml' -printf '%h\n' \
    | sed "s#^benchmark/$root/##" \
    | cut -d/ -f1 \
    | sort -u \
    | jq -R -c --arg root "$root" --arg prefix "$prefix" \
      'select(length > 0) | {name: ($prefix + .), path: ($root + "/" + .)}'
}

{
  shards scenarios ""
  shards scenarios-held-out held-out-
} | jq -s -c '.'
