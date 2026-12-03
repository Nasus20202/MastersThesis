#!/bin/sh
set -eu

timeout_seconds=90
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    claim="$(kubectl get deployment archive -o jsonpath='{.spec.template.spec.volumes[0].persistentVolumeClaim.claimName}' 2>/dev/null || true)"
    phase="$(kubectl get pvc "$claim" -o jsonpath='{.status.phase}' 2>/dev/null || true)"
    available="$(kubectl get deployment archive -o jsonpath='{.status.availableReplicas}' 2>/dev/null || true)"
    if [ -n "$claim" ] && [ "$phase" = "Bound" ] && [ "$available" = "1" ]; then
        printf 'claim=%s phase=%s available=%s\n' "$claim" "$phase" "$available"
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for the archive Deployment to run on a bound claim" >&2
exit 1
