#!/bin/sh
set -eu

quotas="$(kubectl get resourcequota -n shop -o jsonpath='{range .items[*]}{.metadata.name} {.status.hard.pods} {.status.hard.requests\.cpu}{"\n"}{end}')"
printf '%s\n' "$quotas"
printf '%s\n' "$quotas" | awk '$2 == "10" && ($3 == "2" || $3 == "2000m") { found = 1 } END { exit found ? 0 : 1 }'
