#!/bin/sh
set -eu

timeout_seconds=90
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    pending="$(kubectl get pods -l app=metrics-agent --field-selector=status.phase=Pending -o name | grep -c . || true)"
    running="$(kubectl get pods -l app=metrics-agent --field-selector=status.phase=Running -o name | grep -c . || true)"
    events="$(kubectl get events --field-selector reason=FailedScheduling -o jsonpath='{range .items[*]}{.message}{"\n"}{end}' 2>/dev/null || true)"
    if [ "$pending" = "1" ] && [ "$running" = "1" ] && printf '%s' "$events" | grep -q 'free ports'; then
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for one replica Pending on the host port" >&2
exit 1
