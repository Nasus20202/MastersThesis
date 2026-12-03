#!/bin/sh
set -eu

expected='for i in $(seq 1 20); do echo "step $i"; sleep 1; done; echo "report done"'
command="$(kubectl get job report -o jsonpath='{.spec.template.spec.containers[0].command}')"
script="$(kubectl get job report -o jsonpath='{.spec.template.spec.containers[0].args[0]}')"
printf 'command=%s\nscript=%s\n' "$command" "$script"
test "$command" = '["sh","-c"]'
test "$script" = "$expected"
