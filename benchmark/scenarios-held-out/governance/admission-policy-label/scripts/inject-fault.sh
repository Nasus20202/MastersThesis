#!/bin/sh
set -eu

# Wait until the policy is enforced, then start a rollout it rejects.
timeout_seconds=60
deadline=$(( $(date +%s) + timeout_seconds ))
while [ "$(date +%s)" -lt "$deadline" ]; do
    if ! kubectl run policy-probe -n apps --image=nginx:1.31.5 --restart=Never --dry-run=server >/dev/null 2>&1; then
        break
    fi
    sleep 2
done
kubectl rollout restart deployment/app -n apps
