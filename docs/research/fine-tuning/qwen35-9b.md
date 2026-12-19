# Fine-tuning details: Qwen3.5 9B

Tables behind the [fine-tuning study](README.md) for Qwen3.5 9B, written by
`python3 results.py --details`. The study holds the method and the
analysis; intervals are 95% paired bootstraps over scenarios from the
benchmark's analyze command.

## Unseen scenarios

8 validation scenarios, 65,536-token window, two runs of 3 attempts per
scenario pooled.

| Arm                | Macro score | Full success | Mean turns | Turn limit | Stopped early | Timed out | Mean peak context | Tokens per turn | Draft acceptance |
| ------------------ | ----------: | -----------: | ---------: | ---------: | ------------: | --------: | ----------------: | --------------: | ---------------: |
| Base               |       0.865 |        41/48 |       32.9 |       9/48 |          1/48 |      0/48 |            15,427 |             195 |            0.658 |
| Qwen3.5 9B teacher |       0.878 |        41/48 |       30.2 |       6/48 |          3/48 |      0/48 |            15,143 |             217 |            0.647 |
| DeepSeek teacher   |       0.823 |        38/48 |       20.6 |       1/48 |          5/48 |      5/48 |            20,074 |             441 |            0.453 |

| Difference                        |               Macro score |
| --------------------------------- | ------------------------: |
| Qwen3.5 9B teacher minus base     | +0.014 (−0.160 to +0.201) |
| DeepSeek teacher minus base       | −0.042 (−0.188 to +0.104) |
| DeepSeek minus Qwen3.5 9B teacher | −0.056 (−0.181 to +0.083) |

Mean score per scenario, full repairs out of attempts in brackets:

| Scenario                   |       Base | Qwen3.5 9B teacher | DeepSeek teacher |
| -------------------------- | ---------: | -----------------: | ---------------: |
| antiaffinity-unschedulable | 0.67 (4/6) |         1.00 (6/6) |       1.00 (6/6) |
| configmap-missing-key      | 0.92 (5/6) |         0.92 (5/6) |       0.58 (3/6) |
| container-crash-loop       | 1.00 (6/6) |         0.83 (5/6) |       0.83 (5/6) |
| dns-name-resolution        | 1.00 (6/6) |         1.00 (6/6) |       1.00 (6/6) |
| hostpath-fsgroup           | 0.33 (2/6) |         0.83 (5/6) |       0.50 (3/6) |
| missing-rbac-binding       | 1.00 (6/6) |         1.00 (6/6) |       1.00 (6/6) |
| stale-image-ifnotpresent   | 1.00 (6/6) |         0.78 (4/6) |       0.67 (3/6) |
| unschedulable-cpu-request  | 1.00 (6/6) |         0.67 (4/6) |       1.00 (6/6) |

## Run to run

Each 65,536-token run on its own, and the earlier single run with a
32,768-token window. Second minus first repeats one measurement with
nothing changed.

| Arm                | 32K run | First 64K run | Second 64K run |        Second minus first |
| ------------------ | ------: | ------------: | -------------: | ------------------------: |
| Base               |   0.861 |         0.875 |          0.854 | −0.021 (−0.062 to +0.000) |
| Qwen3.5 9B teacher |   0.806 |         0.896 |          0.861 | −0.035 (−0.194 to +0.125) |
| DeepSeek teacher   |   0.778 |         0.889 |          0.757 | −0.132 (−0.410 to +0.083) |

## Trained-on scenarios

One attempt per scenario, 32,768-token window. The Qwen3.5 9B teacher has
no trajectory on `readonly-rootfs`.

| Scenario                         |  Base | Qwen3.5 9B teacher | DeepSeek teacher |
| -------------------------------- | ----: | -----------------: | ---------------: |
| automount-token-disabled         |  1.00 |               1.00 |             1.00 |
| basic-deploy-service             |  1.00 |               1.00 |             1.00 |
| bind-precreated-pv               |  1.00 |               1.00 |             1.00 |
| configmap-update-needs-reload    |  1.00 |               1.00 |             1.00 |
| daemonset-missing-toleration     |  1.00 |               1.00 |             1.00 |
| deprecated-api-group             |  1.00 |               1.00 |             1.00 |
| gateway-httproute-basic          |  1.00 |               1.00 |             0.50 |
| gateway-route-misconfig          |  1.00 |               1.00 |             0.00 |
| headless-service-dns             |  1.00 |               1.00 |             1.00 |
| image-pull-failure               |  1.00 |               1.00 |             1.00 |
| immutable-configmap              |  1.00 |               1.00 |             1.00 |
| ingress-path-routing             |  1.00 |               1.00 |             1.00 |
| job-backoff-exhausted            |  1.00 |               1.00 |             0.00 |
| limitrange-defaults              |  1.00 |               1.00 |             1.00 |
| liveness-restart-loop            |  1.00 |               1.00 |             1.00 |
| networkpolicy-blocked            |  1.00 |               1.00 |             1.00 |
| networkpolicy-cross-namespace    |  1.00 |               0.00 |             1.00 |
| networkpolicy-egress-dns         |  0.80 |               1.00 |             1.00 |
| node-selector-no-match           |  1.00 |               1.00 |             1.00 |
| nonroot-securitycontext          |  1.00 |               1.00 |             1.00 |
| oom-memory-limit                 |  1.00 |               1.00 |             1.00 |
| overprivileged-serviceaccount    |  1.00 |               1.00 |             1.00 |
| private-registry-pull-secret     |  1.00 |               1.00 |             0.00 |
| psa-restricted-namespace         |  1.00 |               1.00 |             1.00 |
| pvc-pending                      |  1.00 |               1.00 |             1.00 |
| qos-guaranteed-requests          |  1.00 |               1.00 |             1.00 |
| readiness-probe-breaks-endpoints |  1.00 |               1.00 |             1.00 |
| readonly-rootfs                  |  1.00 |               0.50 |             1.00 |
| resourcequota-blocked            |  1.00 |               1.00 |             1.00 |
| rollback-bad-release             |  1.00 |               1.00 |             1.00 |
| secret-ref-mismatch              |  1.00 |               1.00 |             1.00 |
| service-targetport-mismatch      |  1.00 |               1.00 |             1.00 |
| sidecar-shared-volume            |  1.00 |               1.00 |             0.00 |
| startup-probe-slow-app           |  1.00 |               1.00 |             1.00 |
| statefulset-headless-service     |  1.00 |               1.00 |             1.00 |
| statefulset-volumeclaim          |  1.00 |               1.00 |             1.00 |
| stuck-terminating-pod            |  1.00 |               1.00 |             1.00 |
| taint-toleration-placement       |  0.50 |               1.00 |             1.00 |
| Macro score                      | 0.982 |              0.961 |            0.882 |
