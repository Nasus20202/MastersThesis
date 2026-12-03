#!/bin/sh
set -eu

timeout_seconds=120
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    ready="$(kubectl get statefulset db -o jsonpath='{.status.readyReplicas}' 2>/dev/null || true)"
    if [ "$ready" = "3" ]; then
        echo "ready_replicas=3"
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for three ready db replicas" >&2
exit 1
