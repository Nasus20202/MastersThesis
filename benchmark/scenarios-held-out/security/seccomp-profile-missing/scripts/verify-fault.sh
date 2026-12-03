#!/bin/sh
set -eu

timeout_seconds=90
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    reasons="$(kubectl get pods -l app=app -o jsonpath='{range .items[*]}{.status.containerStatuses[0].state.waiting.reason}{"\n"}{end}' 2>/dev/null || true)"
    if printf '%s' "$reasons" | grep -q 'CreateContainerError'; then
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for new Pods to fail on the seccomp profile" >&2
exit 1
