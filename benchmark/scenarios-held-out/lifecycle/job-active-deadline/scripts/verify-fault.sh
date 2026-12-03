#!/bin/sh
set -eu

kubectl wait --for=condition=Failed job/report --timeout=60s >/dev/null
reason="$(kubectl get job report -o jsonpath='{.status.conditions[?(@.type=="Failed")].reason}')"
printf 'failed_reason=%s\n' "$reason"
test "$reason" = "DeadlineExceeded"
