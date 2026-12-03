#!/bin/sh
set -eu

timeout_seconds=90
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    logs="$(kubectl logs deployment/node-probe --tail=2 2>/dev/null || true)"
    ready="$(kubectl get deployment node-probe -o jsonpath='{.status.readyReplicas}' 2>/dev/null || true)"
    if printf '%s' "$logs" | grep -q 'probe failed' && [ "${ready:-0}" = "0" ]; then
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for the probe to fail name resolution" >&2
exit 1
