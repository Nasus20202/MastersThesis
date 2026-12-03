#!/bin/sh
set -eu

timeout_seconds=120
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    complete="$(kubectl get job report -o jsonpath='{.status.conditions[?(@.type=="Complete")].status}' 2>/dev/null || true)"
    if [ "$complete" = "True" ]; then
        echo "job report complete"
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for the report Job to complete" >&2
exit 1
