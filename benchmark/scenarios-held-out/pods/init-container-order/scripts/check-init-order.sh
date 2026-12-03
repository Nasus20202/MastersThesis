#!/bin/sh
set -eu

names="$(kubectl get deployment app -o jsonpath='{range .spec.template.spec.initContainers[*]}{.name}{" "}{end}')"
printf 'init_containers=%s\n' "$names"
test "$names" = "fetch-config migrate "
