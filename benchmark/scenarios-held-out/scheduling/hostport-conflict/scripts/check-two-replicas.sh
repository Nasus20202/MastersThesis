#!/bin/sh
set -eu

timeout_seconds=90
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    replicas="$(kubectl get deployment metrics-agent -o jsonpath='{.spec.replicas}' 2>/dev/null || true)"
    available="$(kubectl get deployment metrics-agent -o jsonpath='{.status.availableReplicas}' 2>/dev/null || true)"
    endpoints="$(kubectl get endpointslices -l kubernetes.io/service-name=metrics-agent -o jsonpath='{range .items[*].endpoints[?(@.conditions.ready==true)]}{.addresses[0]}{"\n"}{end}' 2>/dev/null | grep -c . || true)"
    if [ "$replicas" = "2" ] && [ "$available" = "2" ] && [ "$endpoints" = "2" ]; then
        printf 'replicas=%s available=%s ready_endpoints=%s\n' "$replicas" "$available" "$endpoints"
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for two available replicas behind the Service" >&2
exit 1
