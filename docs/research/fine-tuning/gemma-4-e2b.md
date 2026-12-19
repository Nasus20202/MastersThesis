# Fine-tuning details: Gemma 4 E2B

Tables behind the [fine-tuning study](README.md) for Gemma 4 E2B, written by
`python3 results.py --details`. The study holds the method and the
analysis; intervals are 95% paired bootstraps over scenarios from the
benchmark's analyze command.

## Unseen scenarios

8 validation scenarios, 65,536-token window, two runs of 3 attempts per
scenario pooled.

| Arm                | Macro score | Full success | Mean turns | Turn limit | Stopped early | Timed out | Mean peak context | Tokens per turn | Draft acceptance |
| ------------------ | ----------: | -----------: | ---------: | ---------: | ------------: | --------: | ----------------: | --------------: | ---------------: |
| Base               |       0.233 |         9/48 |       11.1 |       0/48 |         39/48 |      0/48 |             7,232 |             349 |            0.402 |
| Qwen3.5 9B teacher |       0.479 |        21/48 |       41.6 |      27/48 |          4/48 |      0/48 |            19,133 |             168 |            0.398 |
| DeepSeek teacher   |       0.181 |         6/48 |       19.2 |       0/48 |         41/48 |      1/48 |            18,870 |             421 |            0.286 |

| Difference                        |               Macro score |
| --------------------------------- | ------------------------: |
| Qwen3.5 9B teacher minus base     | +0.247 (+0.010 to +0.469) |
| DeepSeek teacher minus base       | −0.052 (−0.146 to +0.035) |
| DeepSeek minus Qwen3.5 9B teacher | −0.299 (−0.514 to −0.076) |

Mean score per scenario, full repairs out of attempts in brackets:

| Scenario                   |       Base | Qwen3.5 9B teacher | DeepSeek teacher |
| -------------------------- | ---------: | -----------------: | ---------------: |
| antiaffinity-unschedulable | 0.00 (0/6) |         0.67 (4/6) |       0.00 (0/6) |
| configmap-missing-key      | 0.42 (2/6) |         1.00 (6/6) |       0.33 (1/6) |
| container-crash-loop       | 0.17 (1/6) |         0.00 (0/6) |       0.17 (1/6) |
| dns-name-resolution        | 0.00 (0/6) |         0.50 (3/6) |       0.00 (0/6) |
| hostpath-fsgroup           | 0.33 (2/6) |         0.06 (0/6) |       0.00 (0/6) |
| missing-rbac-binding       | 0.11 (0/6) |         0.56 (3/6) |       0.00 (0/6) |
| stale-image-ifnotpresent   | 0.33 (1/6) |         0.56 (2/6) |       0.28 (0/6) |
| unschedulable-cpu-request  | 0.50 (3/6) |         0.50 (3/6) |       0.67 (4/6) |

## Run to run

Each 65,536-token run on its own, and the earlier single run with a
32,768-token window. Second minus first repeats one measurement with
nothing changed.

| Arm                | 32K run | First 64K run | Second 64K run |        Second minus first |
| ------------------ | ------: | ------------: | -------------: | ------------------------: |
| Base               |   0.271 |         0.229 |          0.236 | +0.007 (−0.125 to +0.139) |
| Qwen3.5 9B teacher |   0.340 |         0.611 |          0.347 | −0.264 (−0.472 to −0.083) |
| DeepSeek teacher   |   0.340 |         0.194 |          0.167 | −0.028 (−0.236 to +0.125) |

## Trained-on scenarios

One attempt per scenario, 32,768-token window. The Qwen3.5 9B teacher has
no trajectory on `readonly-rootfs`.

| Scenario                         |  Base | Qwen3.5 9B teacher | DeepSeek teacher |
| -------------------------------- | ----: | -----------------: | ---------------: |
| automount-token-disabled         |  0.00 |               0.00 |             0.00 |
| basic-deploy-service             |  1.00 |               1.00 |             1.00 |
| bind-precreated-pv               |  1.00 |               1.00 |             0.00 |
| configmap-update-needs-reload    |  1.00 |               1.00 |             1.00 |
| daemonset-missing-toleration     |  0.00 |               1.00 |             0.00 |
| deprecated-api-group             |  1.00 |               1.00 |             1.00 |
| gateway-httproute-basic          |  0.25 |               0.00 |             0.00 |
| gateway-route-misconfig          |  0.00 |               1.00 |             0.00 |
| headless-service-dns             |  1.00 |               1.00 |             1.00 |
| image-pull-failure               |  1.00 |               1.00 |             0.00 |
| immutable-configmap              |  0.33 |               1.00 |             0.00 |
| ingress-path-routing             |  1.00 |               1.00 |             1.00 |
| job-backoff-exhausted            |  1.00 |               0.00 |             0.00 |
| limitrange-defaults              |  1.00 |               1.00 |             1.00 |
| liveness-restart-loop            |  0.00 |               1.00 |             1.00 |
| networkpolicy-blocked            |  0.00 |               0.00 |             0.00 |
| networkpolicy-cross-namespace    |  0.00 |               0.00 |             0.00 |
| networkpolicy-egress-dns         |  0.00 |               0.00 |             0.00 |
| node-selector-no-match           |  0.00 |               1.00 |             0.00 |
| nonroot-securitycontext          |  0.00 |               0.00 |             1.00 |
| oom-memory-limit                 |  1.00 |               1.00 |             0.00 |
| overprivileged-serviceaccount    |  0.50 |               0.50 |             0.00 |
| private-registry-pull-secret     |  0.00 |               1.00 |             0.00 |
| psa-restricted-namespace         |  0.33 |               0.33 |             1.00 |
| pvc-pending                      |  0.00 |               1.00 |             0.00 |
| qos-guaranteed-requests          |  0.33 |               1.00 |             1.00 |
| readiness-probe-breaks-endpoints |  0.00 |               1.00 |             1.00 |
| readonly-rootfs                  |  0.00 |               0.00 |             0.00 |
| resourcequota-blocked            |  1.00 |               1.00 |             1.00 |
| rollback-bad-release             |  0.00 |               0.00 |             1.00 |
| secret-ref-mismatch              |  0.00 |               1.00 |             0.00 |
| service-targetport-mismatch      |  0.00 |               1.00 |             1.00 |
| sidecar-shared-volume            |  0.00 |               1.00 |             0.00 |
| startup-probe-slow-app           |  0.00 |               1.00 |             0.00 |
| statefulset-headless-service     |  0.00 |               0.00 |             1.00 |
| statefulset-volumeclaim          |  0.00 |               0.00 |             0.00 |
| stuck-terminating-pod            |  0.00 |               1.00 |             0.00 |
| taint-toleration-placement       |  1.00 |               0.50 |             1.00 |
| Macro score                      | 0.362 |              0.667 |            0.421 |
