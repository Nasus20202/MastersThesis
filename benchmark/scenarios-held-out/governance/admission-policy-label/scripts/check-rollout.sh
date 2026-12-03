#!/bin/sh
set -eu

kubectl rollout status deployment/app -n apps --timeout=90s
updated="$(kubectl get deployment app -n apps -o jsonpath='{.status.updatedReplicas}')"
available="$(kubectl get deployment app -n apps -o jsonpath='{.status.availableReplicas}')"
printf 'updated=%s available=%s\n' "$updated" "$available"
test "$updated" = "2"
test "$available" = "2"
