#!/bin/sh
set -eu

name="${1:-app}"
kubectl rollout status "deployment/$name" --timeout=90s
desired="$(kubectl get deployment "$name" -o jsonpath='{.spec.replicas}')"
updated="$(kubectl get deployment "$name" -o jsonpath='{.status.updatedReplicas}')"
available="$(kubectl get deployment "$name" -o jsonpath='{.status.availableReplicas}')"
printf 'desired=%s updated=%s available=%s\n' "$desired" "$updated" "$available"
test "$updated" = "$desired"
test "$available" = "$desired"
