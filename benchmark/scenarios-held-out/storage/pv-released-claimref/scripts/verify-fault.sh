#!/bin/sh
set -eu

timeout_seconds=60
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    pv_phase="$(kubectl get pv archive-pv -o jsonpath='{.status.phase}')"
    claim_ref="$(kubectl get pv archive-pv -o jsonpath='{.spec.claimRef.name}')"
    pvc_phase="$(kubectl get pvc archive -o jsonpath='{.status.phase}')"
    if [ "$pv_phase" = "Released" ] && [ "$claim_ref" = "archive-old" ] && [ "$pvc_phase" = "Pending" ]; then
        sleep 5
        test "$(kubectl get pvc archive -o jsonpath='{.status.phase}')" = "Pending"
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for a Released volume and a Pending claim" >&2
exit 1
