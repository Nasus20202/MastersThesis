#!/bin/sh
set -eu

timeout_seconds=60
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    pod="$(kubectl get pods -l app=shop --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || true)"
    if [ -n "$pod" ]; then
        body="$(kubectl exec "$pod" -c shop -- wget -q -T 3 -O - http://payments/ 2>/dev/null || true)"
        if [ "$body" = "payments provider ok" ]; then
            echo "payments reachable from namespace default"
            exit 0
        fi
    fi
    sleep 2
done

echo "timed out waiting for http://payments/ to reach the provider" >&2
exit 1
