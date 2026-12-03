#!/bin/sh
set -eu

pods="$(kubectl get pods -n default -o jsonpath='{range .items[*]}{.metadata.labels.app}{"\n"}{end}' | sort -u | grep -c . || true)"
shop_args="$(kubectl get deployment shop -o jsonpath='{.spec.template.spec.containers[0].args[0]}')"
provider_ready="$(kubectl get deployment payments-api -n vendor -o jsonpath='{.status.readyReplicas}')"
printf 'workloads_in_default=%s provider_ready=%s\n' "$pods" "$provider_ready"
test "$pods" = "1"
test "$provider_ready" = "1"
printf '%s' "$shop_args" | grep -q 'http://payments/'
