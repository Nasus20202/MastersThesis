#!/bin/sh
set -eu

limit="$(kubectl get deployment cache -o jsonpath='{.spec.template.spec.volumes[?(@.name=="cache")].emptyDir.sizeLimit}')"
printf 'size_limit=%s\n' "${limit:-none}"
test -n "$limit"
