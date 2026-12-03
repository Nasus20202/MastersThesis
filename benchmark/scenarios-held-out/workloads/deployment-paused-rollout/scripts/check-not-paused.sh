#!/bin/sh
set -eu

paused="$(kubectl get deployment app -o jsonpath='{.spec.paused}')"
printf 'paused=%s\n' "${paused:-false}"
test "${paused:-false}" != "true"
