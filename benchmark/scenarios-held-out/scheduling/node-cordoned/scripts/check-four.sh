#!/bin/sh
set -eu

replicas="$(kubectl get deployment app -o jsonpath='{.spec.replicas}')"
printf 'replicas=%s\n' "$replicas"
test "$replicas" = "4"
sh "$(dirname "$0")/check-available.sh" app 90
