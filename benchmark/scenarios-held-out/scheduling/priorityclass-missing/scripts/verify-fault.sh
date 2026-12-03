#!/bin/sh
set -eu

timeout_seconds=60
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    events="$(kubectl get events --field-selector reason=FailedCreate -o jsonpath='{range .items[*]}{.message}{"\n"}{end}' 2>/dev/null || true)"
    pods="$(kubectl get pods -l app=app -o name 2>/dev/null | grep -c . || true)"
    if [ "$pods" = "0" ] && printf '%s' "$events" | grep -q 'business-critical'; then
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for Pod creation to fail on the missing PriorityClass" >&2
exit 1
