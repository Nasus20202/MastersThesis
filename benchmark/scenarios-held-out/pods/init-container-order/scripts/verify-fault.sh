#!/bin/sh
set -eu

timeout_seconds=90
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    first="$(kubectl get deployment app -o jsonpath='{.spec.template.spec.initContainers[0].name}')"
    logs="$(kubectl logs -l app=app -c migrate --tail=3 2>/dev/null || true)"
    if [ "$first" = "migrate" ] && printf '%s' "$logs" | grep -q 'config.ini not found'; then
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for the migrate init container to fail" >&2
exit 1
