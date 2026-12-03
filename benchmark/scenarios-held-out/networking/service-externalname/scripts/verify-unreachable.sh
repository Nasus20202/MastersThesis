#!/bin/sh
set -eu

timeout_seconds=60
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    logs="$(kubectl logs deployment/shop --tail=2 2>/dev/null || true)"
    if printf '%s' "$logs" | grep -q 'unreachable'; then
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for the shop application to report the provider unreachable" >&2
exit 1
