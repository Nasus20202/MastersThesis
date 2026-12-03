#!/bin/sh
set -eu

quota_count="$(kubectl get resourcequota -n shop -o name | grep -c . || true)"
if [ "$quota_count" = "0" ]; then
    echo "no ResourceQuota in namespace shop" >&2
    exit 1
fi
kubectl rollout restart deployment/app -n shop >/dev/null
kubectl rollout status deployment/app -n shop --timeout=90s
available="$(kubectl get deployment app -n shop -o jsonpath='{.status.availableReplicas}')"
updated="$(kubectl get deployment app -n shop -o jsonpath='{.status.updatedReplicas}')"
printf 'available=%s updated=%s\n' "$available" "$updated"
test "$available" = "3"
test "$updated" = "3"
