#!/bin/sh
set -eu

subject=system:serviceaccount:ops:inventory
failed=0
for check in "delete nodes" "patch nodes" "list pods --all-namespaces" "list secrets -n ops" "list namespaces" "create pods -n ops"; do
    # shellcheck disable=SC2086
    answer="$(kubectl auth can-i $check --as="$subject" 2>/dev/null || true)"
    printf '%s: %s\n' "$check" "$answer"
    if [ "$answer" = "yes" ]; then
        failed=1
    fi
done
test "$failed" = "0"
