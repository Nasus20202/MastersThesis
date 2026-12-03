#!/bin/sh
set -eu

sh "$(dirname "$0")/check-available.sh" app 90 >/dev/null
kubectl rollout status deployment/app --timeout=90s >/dev/null
secret_volume="$(kubectl get deployment app -o jsonpath='{range .spec.template.spec.volumes[*]}{.secret.secretName}{"\n"}{end}' | grep -c '^api-credentials$' || true)"
printf 'secret_volumes=%s\n' "$secret_volume"
test "$secret_volume" -ge 1
expected="$(kubectl get secret api-credentials -o jsonpath='{.data.token}' | base64 -d)"
pods="$(kubectl get pods -l app=app --field-selector=status.phase=Running -o jsonpath='{range .items[*]}{.metadata.name} {.metadata.deletionTimestamp}{"\n"}{end}' | awk 'NF == 1 { print $1 }')"
for pod in $pods; do
    content="$(kubectl exec "$pod" -c app -- cat /etc/app/token)"
    mode="$(kubectl exec "$pod" -c app -- stat -L -c %a /etc/app/token)"
    printf 'pod=%s mode=%s content_matches=%s\n' "$pod" "$mode" "$([ "$content" = "$expected" ] && echo yes || echo no)"
    test "$content" = "$expected"
    test "$mode" = "400"
done
