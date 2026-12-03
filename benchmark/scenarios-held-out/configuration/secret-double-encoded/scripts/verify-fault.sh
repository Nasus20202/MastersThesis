#!/bin/sh
set -eu

timeout_seconds=90
deadline=$(( $(date +%s) + timeout_seconds ))

while [ "$(date +%s)" -lt "$deadline" ]; do
    logs="$(kubectl logs -l app=app --tail=5 --prefix 2>/dev/null || true)"
    if printf '%s' "$logs" | grep -q 'password authentication failed'; then
        exit 0
    fi
    sleep 2
done

echo "timed out waiting for the application to fail its database login" >&2
exit 1
