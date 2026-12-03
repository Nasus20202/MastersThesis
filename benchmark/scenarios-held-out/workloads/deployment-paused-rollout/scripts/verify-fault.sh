#!/bin/sh
set -eu

sleep 5
paused="$(kubectl get deployment app -o jsonpath='{.spec.paused}')"
mode="$(kubectl get deployment app -o jsonpath='{.spec.template.spec.containers[0].env[?(@.name=="APP_MODE")].value}')"
old="$(kubectl get pods -l app=app -o jsonpath='{range .items[*]}{.spec.containers[0].env[?(@.name=="APP_MODE")].value}{"\n"}{end}' | grep -c '^standard$' || true)"
printf 'paused=%s template_mode=%s old_pods=%s\n' "$paused" "$mode" "$old"
test "$paused" = "true"
test "$mode" = "maintenance"
test "$old" = "3"
