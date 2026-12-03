#!/bin/sh
# Prints one line per db Pod: name, controller revision, SCHEMA_VERSION.
kubectl get pods -l app=db -o jsonpath='{range .items[*]}{.metadata.name} {.metadata.labels.controller-revision-hash} {.spec.containers[0].env[?(@.name=="SCHEMA_VERSION")].value}{"\n"}{end}'
