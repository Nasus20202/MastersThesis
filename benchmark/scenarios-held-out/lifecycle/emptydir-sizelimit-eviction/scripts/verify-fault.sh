#!/bin/sh
set -eu

timeout_seconds=120
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    evicted="$(kubectl get pods -l app=cache -o jsonpath='{range .items[*]}{.status.reason}{"\n"}{end}' 2>/dev/null | grep -c '^Evicted$' || true)"
    if [ "$evicted" -ge 1 ]; then
        printf 'evicted_pods=%s\n' "$evicted"
        exit 0
    fi
    sleep 3
done

echo "timed out waiting for a cache Pod to be evicted" >&2
exit 1
