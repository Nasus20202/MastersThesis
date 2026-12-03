#!/bin/sh
set -eu

timeout_seconds=60
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    selector="$(kubectl get service app -o jsonpath='{.spec.selector.app}')"
    ready="$(kubectl get deployment app -o jsonpath='{.status.readyReplicas}' 2>/dev/null || true)"
    addresses="$(kubectl get endpointslices -l kubernetes.io/service-name=app -o jsonpath='{range .items[*].endpoints[*]}{.addresses[0]}{"\n"}{end}' 2>/dev/null || true)"
    if [ "$selector" = "app-frontend" ] && [ "$ready" = "3" ] && [ -z "$addresses" ]; then
        exit 0
    fi
    sleep 1
done

echo "timed out waiting for a Service without endpoints next to ready Pods" >&2
exit 1
