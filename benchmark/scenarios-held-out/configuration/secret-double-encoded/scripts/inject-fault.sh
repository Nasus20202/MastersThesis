#!/bin/sh
set -eu

kubectl patch secret db-credentials --type=merge -p '{"data":{"password":"YjNKamFHbGtMV3hoYm5SbGNtNHROREk9"}}'
kubectl rollout restart deployment/app
