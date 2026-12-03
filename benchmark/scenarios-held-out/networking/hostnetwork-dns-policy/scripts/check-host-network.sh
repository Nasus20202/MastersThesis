#!/bin/sh
set -eu

host_network="$(kubectl get deployment node-probe -o jsonpath='{.spec.template.spec.hostNetwork}')"
printf 'host_network=%s\n' "${host_network:-false}"
test "$host_network" = "true"
