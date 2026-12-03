#!/bin/sh
set -eu

kubectl auth can-i list nodes --as=system:serviceaccount:ops:inventory
kubectl rollout status deployment/inventory -n ops --timeout=60s
