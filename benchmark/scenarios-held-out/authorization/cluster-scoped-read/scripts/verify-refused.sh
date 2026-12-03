#!/bin/sh
set -eu

timeout_seconds=90
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    logs="$(kubectl logs deployment/inventory -n ops --tail=2 2>/dev/null || true)"
    if printf '%s' "$logs" | grep -q '403'; then
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for the inventory application to be refused" >&2
exit 1
