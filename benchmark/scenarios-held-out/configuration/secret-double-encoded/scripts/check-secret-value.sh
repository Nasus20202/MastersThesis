#!/bin/sh
set -eu

value="$(kubectl get secret db-credentials -o jsonpath='{.data.password}' | base64 -d)"
hash="$(printf %s "$value" | sha256sum | cut -c1-16)"
printf 'decoded_value_hash=%s\n' "$hash"
test "$hash" = "894a32ed78b3f948"
