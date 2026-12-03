#!/bin/sh
set -eu

for node in $(kubectl get nodes -o jsonpath='{.items[*].metadata.name}'); do
    kubectl cordon "$node"
done
kubectl scale deployment/app --replicas=4
