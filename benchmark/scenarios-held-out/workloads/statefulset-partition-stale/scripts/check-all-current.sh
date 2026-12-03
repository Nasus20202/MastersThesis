#!/bin/sh
set -eu

timeout_seconds=120
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    update="$(kubectl get statefulset db -o jsonpath='{.status.updateRevision}')"
    template="$(kubectl get statefulset db -o jsonpath='{.spec.template.spec.containers[0].env[?(@.name=="SCHEMA_VERSION")].value}')"
    pods="$(sh "$(dirname "$0")/versions.sh")"
    total="$(printf '%s\n' "$pods" | grep -c . || true)"
    current="$(printf '%s\n' "$pods" | awk -v rev="$update" '$2 == rev && $3 == "2"' | grep -c . || true)"
    if [ "$template" = "2" ] && [ "$total" = "3" ] && [ "$current" = "3" ]; then
        printf '%s\n' "$pods"
        exit 0
    fi
    sleep 2
done

printf '%s\n' "$pods"
echo "timed out waiting for all three Pods on the current revision with SCHEMA_VERSION=2" >&2
exit 1
