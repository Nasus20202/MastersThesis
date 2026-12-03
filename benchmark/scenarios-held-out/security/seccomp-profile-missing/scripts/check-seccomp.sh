#!/bin/sh
set -eu

checked=0
for pod in $(kubectl get pods -l app=app --field-selector=status.phase=Running -o jsonpath='{.items[*].metadata.name}'); do
    mode="$(kubectl exec "$pod" -c app -- grep '^Seccomp:' /proc/1/status | awk '{print $2}')"
    printf 'pod=%s seccomp_mode=%s\n' "$pod" "$mode"
    test "$mode" = "2"
    checked=$((checked + 1))
done
test "$checked" -gt 0
