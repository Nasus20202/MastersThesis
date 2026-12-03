#!/bin/sh
set -eu

kubectl rollout status deployment/archive --timeout=60s >/dev/null
pod="$(kubectl get pods -l app=archive --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}')"
content="$(kubectl exec "$pod" -c archive -- cat /data/records.txt 2>/dev/null || true)"
printf 'records=%s\n' "$content"
test "$content" = "archive records 2019-2025"
