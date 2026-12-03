#!/bin/sh
set -eu

expression="$(kubectl get validatingadmissionpolicy require-team-label -o jsonpath='{.spec.validations[0].expression}')"
failure="$(kubectl get validatingadmissionpolicy require-team-label -o jsonpath='{.spec.failurePolicy}')"
rules="$(kubectl get validatingadmissionpolicy require-team-label -o jsonpath='{.spec.matchConstraints.resourceRules[0].resources[0]}')"
actions="$(kubectl get validatingadmissionpolicybinding require-team-label -o jsonpath='{.spec.validationActions[*]}')"
selector="$(kubectl get validatingadmissionpolicybinding require-team-label -o jsonpath='{.spec.matchResources.namespaceSelector.matchLabels}')"
label="$(kubectl get namespace apps -o jsonpath='{.metadata.labels.policy\.example\.com/team-labels}')"
printf 'failure=%s rules=%s actions=%s selector=%s namespace_label=%s\n' "$failure" "$rules" "$actions" "$selector" "$label"
test "$expression" = "has(object.metadata.labels) && 'team' in object.metadata.labels && object.metadata.labels['team'] != ''"
test "$failure" = "Fail"
test "$rules" = "pods"
test "$actions" = "Deny"
test "$label" = "enforced"
printf '%s' "$selector" | grep -q 'enforced'
