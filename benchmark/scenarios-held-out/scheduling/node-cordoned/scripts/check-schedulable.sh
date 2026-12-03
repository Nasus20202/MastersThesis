#!/bin/sh
set -eu

nodes="$(kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name} {.spec.unschedulable}{"\n"}{end}')"
printf '%s\n' "$nodes"
if printf '%s\n' "$nodes" | grep -q ' true$'; then
    exit 1
fi
tolerating="$(kubectl get deployment app -o jsonpath='{.spec.template.spec.tolerations[*].key}')"
printf 'tolerations=%s\n' "$tolerating"
if printf '%s' "$tolerating" | grep -q 'node.kubernetes.io/unschedulable'; then
    exit 1
fi
