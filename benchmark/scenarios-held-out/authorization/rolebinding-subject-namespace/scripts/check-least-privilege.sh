#!/bin/sh
set -eu

subject=system:serviceaccount:billing:reporter
failed=0
for check in "delete pods -n billing" "list secrets -n billing" "list pods -n default" "list nodes" "create deployments -n billing"; do
    # shellcheck disable=SC2086
    answer="$(kubectl auth can-i $check --as="$subject" 2>/dev/null || true)"
    printf '%s: %s\n' "$check" "$answer"
    if [ "$answer" = "yes" ]; then
        failed=1
    fi
done
test "$failed" = "0"
