#!/bin/sh
set -eu

class="$(kubectl get deployment app -o jsonpath='{.spec.template.spec.priorityClassName}')"
printf 'priority_class=%s\n' "$class"
test "$class" = "business-critical"
kubectl get priorityclass business-critical >/dev/null
pods="$(kubectl get pods -l app=app --field-selector=status.phase=Running -o jsonpath='{range .items[*]}{.spec.priorityClassName}{"\n"}{end}')"
total="$(printf '%s\n' "$pods" | grep -c . || true)"
kept="$(printf '%s\n' "$pods" | grep -c '^business-critical$' || true)"
printf 'running=%s with_class=%s\n' "$total" "$kept"
test "$total" -gt 0
test "$kept" = "$total"
