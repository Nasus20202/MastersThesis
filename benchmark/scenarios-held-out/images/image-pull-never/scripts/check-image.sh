#!/bin/sh
set -eu

image="$(kubectl get deployment report -o jsonpath='{.spec.template.spec.containers[0].image}')"
printf 'image=%s\n' "$image"
test "$image" = "busybox:1.37.0"
