#!/bin/sh
# The current revision must be fully rolled out, and for 100 seconds none of
# its Pods may be evicted. Evictions for an exceeded emptyDir limit come 40 to
# 60 seconds after a Pod starts, so the window covers at least one cycle.
set -eu

sh "$(dirname "$0")/check-rollout-complete.sh" cache
revision="$(kubectl get deployment cache -o jsonpath='{.metadata.annotations.deployment\.kubernetes\.io/revision}')"
hash="$(kubectl get rs -l app=cache -o jsonpath="{range .items[?(@.metadata.annotations.deployment\.kubernetes\.io/revision==\"$revision\")]}{.metadata.labels.pod-template-hash}{end}")"
printf 'revision=%s pod_template_hash=%s\n' "$revision" "$hash"
test -n "$hash"

evicted=0
for _ in $(seq 1 20); do
    sleep 5
    evicted="$(kubectl get pods -l "app=cache,pod-template-hash=$hash" -o jsonpath='{range .items[*]}{.status.reason}{"\n"}{end}' | grep -c '^Evicted$' || true)"
    if [ "$evicted" != "0" ]; then
        break
    fi
done
ready="$(kubectl get pods -l "app=cache,pod-template-hash=$hash" -o jsonpath='{range .items[?(@.status.containerStatuses[0].ready==true)]}{.metadata.name}{"\n"}{end}' | grep -c . || true)"
printf 'evicted=%s ready=%s\n' "$evicted" "$ready"
test "$evicted" = "0"
test "$ready" -ge 1
