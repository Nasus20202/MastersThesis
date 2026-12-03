#!/bin/sh
set -eu

timeout_seconds=60
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    reason="$(kubectl get pods -l app=report -o jsonpath='{.items[0].status.containerStatuses[0].state.waiting.reason}' 2>/dev/null || true)"
    if [ "$reason" = "ErrImageNeverPull" ]; then
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for ErrImageNeverPull" >&2
exit 1
