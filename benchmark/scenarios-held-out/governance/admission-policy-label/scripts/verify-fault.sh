#!/bin/sh
set -eu

timeout_seconds=60
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    events="$(kubectl get events -n apps --field-selector reason=FailedCreate -o jsonpath='{range .items[*]}{.message}{"\n"}{end}' 2>/dev/null || true)"
    if printf '%s' "$events" | grep -q 'team label'; then
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for the policy to reject the new Pods" >&2
exit 1
