# Fine-tuning details: Qwen3.5 4B

Tables behind the [fine-tuning study](README.md) for Qwen3.5 4B, written by
`python3 results.py --details`. The study holds the method and the
analysis; intervals are 95% paired bootstraps over scenarios from the
benchmark's analyze command.

## Unseen scenarios

8 validation scenarios, 65,536-token window, two runs of 3 attempts per
scenario pooled.

| Arm                | Macro score | Full success | Mean turns | Turn limit | Stopped early | Timed out | Mean peak context | Tokens per turn | Draft acceptance |
| ------------------ | ----------: | -----------: | ---------: | ---------: | ------------: | --------: | ----------------: | --------------: | ---------------: |
| Base               |       0.653 |        29/48 |       42.6 |      26/48 |          3/48 |      0/48 |            17,795 |             180 |            0.621 |
| Qwen3.5 9B teacher |       0.663 |        29/48 |       35.5 |      18/48 |          4/48 |      0/48 |            18,706 |             241 |            0.596 |
| DeepSeek teacher   |       0.691 |        32/48 |       25.6 |       3/48 |          3/48 |     13/48 |            26,852 |             584 |            0.402 |

| Difference                        |               Macro score |
| --------------------------------- | ------------------------: |
| Qwen3.5 9B teacher minus base     | +0.010 (−0.125 to +0.149) |
| DeepSeek teacher minus base       | +0.038 (−0.104 to +0.184) |
| DeepSeek minus Qwen3.5 9B teacher | +0.028 (−0.201 to +0.250) |

Mean score per scenario, full repairs out of attempts in brackets:

| Scenario                   |       Base | Qwen3.5 9B teacher | DeepSeek teacher |
| -------------------------- | ---------: | -----------------: | ---------------: |
| antiaffinity-unschedulable | 0.56 (3/6) |         0.50 (3/6) |       1.00 (6/6) |
| configmap-missing-key      | 0.83 (4/6) |         0.92 (5/6) |       0.92 (5/6) |
| container-crash-loop       | 0.67 (4/6) |         0.67 (4/6) |       0.67 (4/6) |
| dns-name-resolution        | 1.00 (6/6) |         1.00 (6/6) |       0.67 (4/6) |
| hostpath-fsgroup           | 0.17 (1/6) |         0.56 (3/6) |       0.00 (0/6) |
| missing-rbac-binding       | 0.83 (5/6) |         1.00 (6/6) |       1.00 (6/6) |
| stale-image-ifnotpresent   | 0.67 (3/6) |         0.33 (0/6) |       0.78 (4/6) |
| unschedulable-cpu-request  | 0.50 (3/6) |         0.33 (2/6) |       0.50 (3/6) |

## Run to run

Each 65,536-token run on its own, and the earlier single run with a
32,768-token window. Second minus first repeats one measurement with
nothing changed.

| Arm                | 32K run | First 64K run | Second 64K run |        Second minus first |
| ------------------ | ------: | ------------: | -------------: | ------------------------: |
| Base               |   0.688 |         0.583 |          0.722 | +0.139 (−0.167 to +0.431) |
| Qwen3.5 9B teacher |   0.861 |         0.576 |          0.750 | +0.174 (+0.021 to +0.396) |
| DeepSeek teacher   |   0.667 |         0.708 |          0.674 | −0.035 (−0.181 to +0.104) |

## Trained-on scenarios

One attempt per scenario, 32,768-token window. The Qwen3.5 9B teacher has
no trajectory on `readonly-rootfs`.

| Scenario                         |  Base | Qwen3.5 9B teacher | DeepSeek teacher |
| -------------------------------- | ----: | -----------------: | ---------------: |
| automount-token-disabled         |  1.00 |               0.00 |             1.00 |
| basic-deploy-service             |  1.00 |               1.00 |             1.00 |
| bind-precreated-pv               |  1.00 |               1.00 |             1.00 |
| configmap-update-needs-reload    |  1.00 |               1.00 |             1.00 |
| daemonset-missing-toleration     |  1.00 |               1.00 |             1.00 |
| deprecated-api-group             |  1.00 |               1.00 |             0.00 |
| gateway-httproute-basic          |  1.00 |               0.50 |             1.00 |
| gateway-route-misconfig          |  1.00 |               1.00 |             0.00 |
| headless-service-dns             |  1.00 |               1.00 |             1.00 |
| image-pull-failure               |  1.00 |               1.00 |             1.00 |
| immutable-configmap              |  0.33 |               1.00 |             1.00 |
| ingress-path-routing             |  1.00 |               1.00 |             0.00 |
| job-backoff-exhausted            |  1.00 |               1.00 |             1.00 |
| limitrange-defaults              |  1.00 |               1.00 |             1.00 |
| liveness-restart-loop            |  0.00 |               1.00 |             1.00 |
| networkpolicy-blocked            |  1.00 |               1.00 |             0.00 |
| networkpolicy-cross-namespace    |  1.00 |               0.00 |             1.00 |
| networkpolicy-egress-dns         |  0.80 |               0.00 |             0.00 |
| node-selector-no-match           |  0.00 |               1.00 |             1.00 |
| nonroot-securitycontext          |  1.00 |               1.00 |             1.00 |
| oom-memory-limit                 |  1.00 |               1.00 |             1.00 |
| overprivileged-serviceaccount    |  1.00 |               1.00 |             1.00 |
| private-registry-pull-secret     |  1.00 |               1.00 |             0.00 |
| psa-restricted-namespace         |  0.33 |               1.00 |             0.33 |
| pvc-pending                      |  1.00 |               1.00 |             1.00 |
| qos-guaranteed-requests          |  1.00 |               1.00 |             1.00 |
| readiness-probe-breaks-endpoints |  1.00 |               1.00 |             1.00 |
| readonly-rootfs                  |  0.00 |               0.00 |             0.00 |
| resourcequota-blocked            |  0.25 |               1.00 |             1.00 |
| rollback-bad-release             |  1.00 |               1.00 |             1.00 |
| secret-ref-mismatch              |  1.00 |               0.67 |             0.67 |
| service-targetport-mismatch      |  1.00 |               1.00 |             1.00 |
| sidecar-shared-volume            |  1.00 |               1.00 |             0.00 |
| startup-probe-slow-app           |  1.00 |               1.00 |             1.00 |
| statefulset-headless-service     |  0.50 |               0.50 |             1.00 |
| statefulset-volumeclaim          |  1.00 |               1.00 |             1.00 |
| stuck-terminating-pod            |  1.00 |               0.67 |             1.00 |
| taint-toleration-placement       |  1.00 |               1.00 |             1.00 |
| Macro score                      | 0.848 |              0.851 |            0.763 |
