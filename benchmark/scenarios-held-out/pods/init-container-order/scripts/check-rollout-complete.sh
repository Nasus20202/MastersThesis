#!/bin/sh
set -eu

kubectl rollout status deployment/app --timeout=90s
desired="$(kubectl get deployment app -o jsonpath='{.spec.replicas}')"
updated="$(kubectl get deployment app -o jsonpath='{.status.updatedReplicas}')"
available="$(kubectl get deployment app -o jsonpath='{.status.availableReplicas}')"
printf 'desired=%s updated=%s available=%s\n' "$desired" "$updated" "$available"
test "$updated" = "$desired"
test "$available" = "$desired"
