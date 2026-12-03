#!/bin/sh
set -eu

timeout_seconds=90
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    updated="$(kubectl get deployment app -o jsonpath='{.status.updatedReplicas}' 2>/dev/null || true)"
    available="$(kubectl get deployment app -o jsonpath='{.status.availableReplicas}' 2>/dev/null || true)"
    total="$(kubectl get deployment app -o jsonpath='{.status.replicas}' 2>/dev/null || true)"
    modes="$(kubectl get pods -l app=app --field-selector=status.phase=Running -o jsonpath='{range .items[*]}{.spec.containers[0].env[?(@.name=="APP_MODE")].value}{"\n"}{end}' 2>/dev/null || true)"
    running="$(printf '%s\n' "$modes" | grep -c . || true)"
    current="$(printf '%s\n' "$modes" | grep -c '^maintenance$' || true)"
    if [ "$updated" = "3" ] && [ "$available" = "3" ] && [ "$total" = "3" ] && [ "$running" = "3" ] && [ "$current" = "3" ]; then
        printf 'pods_with_maintenance=%s\n' "$current"
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for three available Pods with APP_MODE=maintenance" >&2
exit 1
