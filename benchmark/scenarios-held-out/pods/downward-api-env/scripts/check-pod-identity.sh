#!/bin/sh
set -eu

kubectl rollout status deployment/app --timeout=90s >/dev/null
pods="$(kubectl get pods -l app=app --field-selector=status.phase=Running -o jsonpath='{range .items[*]}{.metadata.name} {.metadata.namespace} {.metadata.deletionTimestamp}{"\n"}{end}')"
checked=0
while read -r name namespace deleting; do
    [ -n "$name" ] || continue
    [ -z "$deleting" ] || continue
    actual_name="$(kubectl exec "$name" -c app -- printenv POD_NAME || true)"
    actual_namespace="$(kubectl exec "$name" -c app -- printenv POD_NAMESPACE || true)"
    printf 'pod=%s POD_NAME=%s POD_NAMESPACE=%s\n' "$name" "$actual_name" "$actual_namespace"
    test "$actual_name" = "$name"
    test "$actual_namespace" = "$namespace"
    checked=$((checked + 1))
done <<PODS
$pods
PODS
printf 'pods_checked=%s\n' "$checked"
test "$checked" -gt 0
