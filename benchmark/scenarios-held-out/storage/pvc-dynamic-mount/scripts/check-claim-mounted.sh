#!/bin/sh
set -eu

kubectl rollout status deployment/app --timeout=90s >/dev/null
mount_name="$(kubectl get deployment app -o jsonpath='{.spec.template.spec.containers[?(@.name=="app")].volumeMounts[?(@.mountPath=="/usr/share/nginx/html/data")].name}')"
test -n "$mount_name" || { echo "nothing is mounted at /usr/share/nginx/html/data" >&2; exit 1; }
claim="$(kubectl get deployment app -o jsonpath="{.spec.template.spec.volumes[?(@.name==\"$mount_name\")].persistentVolumeClaim.claimName}")"
test -n "$claim" || { echo "volume $mount_name is not a PersistentVolumeClaim" >&2; exit 1; }
phase="$(kubectl get pvc "$claim" -o jsonpath='{.status.phase}')"
size="$(kubectl get pvc "$claim" -o jsonpath='{.spec.resources.requests.storage}')"
class="$(kubectl get pvc "$claim" -o jsonpath='{.spec.storageClassName}')"
default_class="$(kubectl get storageclass -o jsonpath='{range .items[?(@.metadata.annotations.storageclass\.kubernetes\.io/is-default-class=="true")]}{.metadata.name}{end}')"
printf 'claim=%s phase=%s size=%s class=%s default_class=%s\n' "$claim" "$phase" "$size" "$class" "$default_class"
test "$phase" = "Bound"
case "$size" in 1Gi | 1024Mi) ;; *) echo "claim requests $size, not 1Gi" >&2; exit 1 ;; esac
test "$class" = "$default_class"
