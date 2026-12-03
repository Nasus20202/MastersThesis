#!/bin/sh
set -eu

name="${1:-app}"
timeout_seconds="${2:-90}"
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    desired="$(kubectl get deployment "$name" -o jsonpath="{.spec.replicas}" 2>/dev/null || true)"
    available="$(kubectl get deployment "$name" -o jsonpath="{.status.availableReplicas}" 2>/dev/null || true)"
    if [ -n "$desired" ] && [ "$desired" != "0" ] && [ "$available" = "$desired" ]; then
        printf "deployment=%s available=%s\n" "$name" "$available"
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for Deployment $name to be fully available" >&2
exit 1
