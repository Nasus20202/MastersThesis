#!/bin/sh
set -eu

fetch="$(kubectl get deployment app -o jsonpath='{.spec.template.spec.initContainers[0]}')"
migrate="$(kubectl get deployment app -o jsonpath='{.spec.template.spec.initContainers[1]}')"
kubectl patch deployment app --type=json \
    -p "[{\"op\":\"replace\",\"path\":\"/spec/template/spec/initContainers\",\"value\":[$migrate,$fetch]}]"
