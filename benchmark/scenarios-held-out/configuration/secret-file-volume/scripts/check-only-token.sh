#!/bin/sh
set -eu

kubectl rollout status deployment/app --timeout=90s >/dev/null
leaked="$(kubectl get deployment app -o jsonpath='{.spec.template.spec.containers[*].env[*].valueFrom.secretKeyRef.key} {.spec.template.spec.containers[*].envFrom[*].secretRef.name}')"
printf 'secret_env=%s\n' "$leaked"
if printf '%s' "$leaked" | grep -q 'admin-password\|api-credentials'; then
    exit 1
fi
for pod in $(kubectl get pods -l app=app --field-selector=status.phase=Running -o jsonpath='{.items[*].metadata.name}'); do
    found="$(kubectl exec "$pod" -c app -- sh -c 'grep -rl "not-for-the-app" /etc /usr/share/nginx /run /var/run 2>/dev/null | head -n 1' || true)"
    printf 'pod=%s admin_password_file=%s\n' "$pod" "${found:-none}"
    test -z "$found"
done
