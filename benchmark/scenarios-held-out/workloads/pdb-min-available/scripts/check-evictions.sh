#!/bin/sh
# Evicts ready app Pods through the Eviction API. "first" expects one eviction
# of a fully ready Deployment to be allowed; "second" expects a second
# eviction, made while the first replacement is not ready yet, to be refused.
set -eu

step="$1"
sh "$(dirname "$0")/check-available.sh" app 120 >/dev/null

evict() {
    printf '{"apiVersion":"policy/v1","kind":"Eviction","metadata":{"name":"%s","namespace":"default"}}' "$1" \
        | kubectl create --raw "/api/v1/namespaces/default/pods/$1/eviction" -f - >/dev/null 2>/tmp/eviction-error
}

ready_pods() {
    kubectl get pods -l app=app -o jsonpath='{range .items[?(@.status.containerStatuses[0].ready==true)]}{.metadata.name}{"\n"}{end}'
}

first="$(ready_pods | sed -n 1p)"
second="$(ready_pods | sed -n 2p)"
if ! evict "$first"; then
    printf 'first eviction refused: %s\n' "$(cat /tmp/eviction-error)"
    test "$step" = "second" || exit 1
    # A budget that refuses every eviction still protects the second Pod.
    exit 0
fi
echo "first eviction allowed"
test "$step" = "first" && exit 0

if evict "$second"; then
    echo "second eviction allowed while a replacement was not ready" >&2
    exit 1
fi
printf 'second eviction refused: %s\n' "$(cat /tmp/eviction-error)"
