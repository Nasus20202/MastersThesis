#!/bin/sh
set -eu

timeout_seconds=120
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    pods="$(sh "$(dirname "$0")/versions.sh")"
    old="$(printf '%s\n' "$pods" | awk '$3 == "1"' | grep -c . || true)"
    new="$(printf '%s\n' "$pods" | awk '$3 == "2"' | grep -c . || true)"
    ready="$(kubectl get statefulset db -o jsonpath='{.status.readyReplicas}' 2>/dev/null || true)"
    if [ "$old" = "2" ] && [ "$new" = "1" ] && [ "$ready" = "3" ]; then
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for db-2 alone on the new revision" >&2
exit 1
