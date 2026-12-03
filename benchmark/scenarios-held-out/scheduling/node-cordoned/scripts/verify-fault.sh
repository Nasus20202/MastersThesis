#!/bin/sh
set -eu

timeout_seconds=60
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    pending="$(kubectl get pods -l app=app --field-selector=status.phase=Pending -o name | grep -c . || true)"
    running="$(kubectl get pods -l app=app --field-selector=status.phase=Running -o name | grep -c . || true)"
    if [ "$pending" = "2" ] && [ "$running" = "2" ]; then
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for two Pending Pods next to two running ones" >&2
exit 1
