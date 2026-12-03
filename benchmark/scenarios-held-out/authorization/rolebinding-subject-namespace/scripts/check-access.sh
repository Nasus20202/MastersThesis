#!/bin/sh
set -eu

subject=system:serviceaccount:billing:reporter
kubectl auth can-i list pods -n billing --as="$subject"
kubectl rollout status deployment/reporter -n billing --timeout=60s
