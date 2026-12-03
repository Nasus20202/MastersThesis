#!/bin/sh
set -eu

kubectl rollout status deployment/app --timeout=90s >/dev/null
marker="grader-$(date +%s)"
pod="$(kubectl get pods -l app=app --field-selector=status.phase=Running -o jsonpath='{range .items[*]}{.metadata.name} {.metadata.deletionTimestamp}{"\n"}{end}' | awk 'NF == 1 { print $1; exit }')"
kubectl exec "$pod" -c app -- sh -c "mkdir -p /usr/share/nginx/html/data && echo $marker > /usr/share/nginx/html/data/grader-marker"
kubectl delete pod "$pod" --wait=true >/dev/null

timeout_seconds=90
deadline=$(( $(date +%s) + timeout_seconds ))
while [ "$(date +%s)" -lt "$deadline" ]; do
    new_pod="$(kubectl get pods -l app=app --field-selector=status.phase=Running -o jsonpath='{range .items[?(@.status.containerStatuses[0].ready==true)]}{.metadata.name}{"\n"}{end}' 2>/dev/null | grep -v "^$pod$" | head -n 1 || true)"
    if [ -n "$new_pod" ]; then
        content="$(kubectl exec "$new_pod" -c app -- cat /usr/share/nginx/html/data/grader-marker 2>/dev/null || true)"
        printf 'new_pod=%s content=%s\n' "$new_pod" "$content"
        test "$content" = "$marker"
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for a replacement Pod" >&2
exit 1
