# Fine-tuning details: Gemma 4 E4B

Tables behind the [fine-tuning study](README.md) for Gemma 4 E4B, written by
`python3 results.py --details`. The study holds the method and the
analysis; intervals are 95% paired bootstraps over scenarios from the
benchmark's analyze command.

## Unseen scenarios

8 validation scenarios, 65,536-token window, two runs of 3 attempts per
scenario pooled.

| Arm                | Macro score | Full success | Mean turns | Turn limit | Stopped early | Timed out | Mean peak context | Tokens per turn | Draft acceptance |
| ------------------ | ----------: | -----------: | ---------: | ---------: | ------------: | --------: | ----------------: | --------------: | ---------------: |
| Base               |       0.639 |        29/48 |       12.1 |       0/48 |         19/48 |      0/48 |             7,212 |             286 |            0.537 |
| Qwen3.5 9B teacher |       0.750 |        35/48 |       34.7 |      14/48 |          2/48 |      0/48 |            16,342 |             190 |            0.508 |
| DeepSeek teacher   |       0.684 |        30/48 |       20.5 |       2/48 |          9/48 |      7/48 |            22,118 |             470 |            0.394 |

| Difference                        |               Macro score |
| --------------------------------- | ------------------------: |
| Qwen3.5 9B teacher minus base     | +0.111 (−0.118 to +0.333) |
| DeepSeek teacher minus base       | +0.045 (−0.083 to +0.167) |
| DeepSeek minus Qwen3.5 9B teacher | −0.066 (−0.222 to +0.122) |

Mean score per scenario, full repairs out of attempts in brackets:

| Scenario                   |       Base | Qwen3.5 9B teacher | DeepSeek teacher |
| -------------------------- | ---------: | -----------------: | ---------------: |
| antiaffinity-unschedulable | 0.67 (4/6) |         1.00 (6/6) |       0.67 (4/6) |
| configmap-missing-key      | 0.83 (5/6) |         1.00 (6/6) |       0.92 (5/6) |
| container-crash-loop       | 0.17 (1/6) |         0.83 (5/6) |       0.50 (3/6) |
| dns-name-resolution        | 0.67 (4/6) |         1.00 (6/6) |       0.89 (5/6) |
| hostpath-fsgroup           | 0.33 (2/6) |         0.22 (1/6) |       0.33 (2/6) |
| missing-rbac-binding       | 0.72 (3/6) |         0.83 (5/6) |       0.78 (4/6) |
| stale-image-ifnotpresent   | 0.89 (5/6) |         0.78 (4/6) |       0.56 (2/6) |
| unschedulable-cpu-request  | 0.83 (5/6) |         0.33 (2/6) |       0.83 (5/6) |

## Run to run

Each 65,536-token run on its own, and the earlier single run with a
32,768-token window. Second minus first repeats one measurement with
nothing changed.

| Arm                | 32K run | First 64K run | Second 64K run |        Second minus first |
| ------------------ | ------: | ------------: | -------------: | ------------------------: |
| Base               |   0.576 |         0.667 |          0.611 | −0.056 (−0.333 to +0.236) |
| Qwen3.5 9B teacher |   0.611 |         0.722 |          0.778 | +0.056 (−0.056 to +0.167) |
| DeepSeek teacher   |   0.569 |         0.701 |          0.667 | −0.035 (−0.174 to +0.111) |

## Trained-on scenarios

One attempt per scenario, 32,768-token window. The Qwen3.5 9B teacher has
no trajectory on `readonly-rootfs`.

| Scenario                         |  Base | Qwen3.5 9B teacher | DeepSeek teacher |
| -------------------------------- | ----: | -----------------: | ---------------: |
| automount-token-disabled         |  0.00 |               1.00 |             1.00 |
| basic-deploy-service             |  1.00 |               1.00 |             1.00 |
| bind-precreated-pv               |  1.00 |               1.00 |             1.00 |
| configmap-update-needs-reload    |  1.00 |               1.00 |             0.33 |
| daemonset-missing-toleration     |  0.00 |               0.00 |             1.00 |
| deprecated-api-group             |  1.00 |               1.00 |             1.00 |
| gateway-httproute-basic          |  0.25 |               0.25 |             0.00 |
| gateway-route-misconfig          |  0.00 |               1.00 |             1.00 |
| headless-service-dns             |  1.00 |               1.00 |             1.00 |
| image-pull-failure               |  1.00 |               1.00 |             1.00 |
| immutable-configmap              |  0.33 |               1.00 |             0.67 |
| ingress-path-routing             |  1.00 |               1.00 |             0.33 |
| job-backoff-exhausted            |  0.00 |               1.00 |             1.00 |
| limitrange-defaults              |  1.00 |               1.00 |             1.00 |
| liveness-restart-loop            |  1.00 |               0.00 |             1.00 |
| networkpolicy-blocked            |  1.00 |               1.00 |             1.00 |
| networkpolicy-cross-namespace    |  1.00 |               0.00 |             1.00 |
| networkpolicy-egress-dns         |  0.00 |               0.00 |             1.00 |
| node-selector-no-match           |  0.00 |               1.00 |             1.00 |
| nonroot-securitycontext          |  0.00 |               1.00 |             1.00 |
| oom-memory-limit                 |  1.00 |               1.00 |             1.00 |
| overprivileged-serviceaccount    |  0.00 |               1.00 |             0.00 |
| private-registry-pull-secret     |  1.00 |               1.00 |             0.00 |
| psa-restricted-namespace         |  0.67 |               1.00 |             1.00 |
| pvc-pending                      |  1.00 |               0.00 |             0.00 |
| qos-guaranteed-requests          |  1.00 |               1.00 |             1.00 |
| readiness-probe-breaks-endpoints |  1.00 |               1.00 |             1.00 |
| readonly-rootfs                  |  0.00 |               0.00 |             0.00 |
| resourcequota-blocked            |  0.75 |               1.00 |             1.00 |
| rollback-bad-release             |  0.50 |               1.00 |             1.00 |
| secret-ref-mismatch              |  0.00 |               1.00 |             1.00 |
| service-targetport-mismatch      |  1.00 |               1.00 |             1.00 |
| sidecar-shared-volume            |  1.00 |               1.00 |             0.00 |
| startup-probe-slow-app           |  0.00 |               1.00 |             1.00 |
| statefulset-headless-service     |  0.00 |               1.00 |             1.00 |
| statefulset-volumeclaim          |  1.00 |               1.00 |             0.00 |
| stuck-terminating-pod            |  1.00 |               1.00 |             1.00 |
| taint-toleration-placement       |  1.00 |               1.00 |             1.00 |
| Macro score                      | 0.618 |              0.822 |            0.772 |
