#!/bin/sh
set -eu

account="$(kubectl get deployment app -o jsonpath='{.spec.template.spec.serviceAccountName}')"
printf 'service_account=%s\n' "$account"
test "$account" = "app-runner"
kubectl get serviceaccount app-runner >/dev/null
pods="$(kubectl get pods -l app=app --field-selector=status.phase=Running -o jsonpath='{range .items[*]}{.spec.serviceAccountName}{"\n"}{end}')"
total="$(printf '%s\n' "$pods" | grep -c . || true)"
kept="$(printf '%s\n' "$pods" | grep -c '^app-runner$' || true)"
printf 'running=%s with_account=%s\n' "$total" "$kept"
test "$total" -gt 0
test "$kept" = "$total"
