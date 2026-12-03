# Scenario catalogue

Evaluator-only. This file records scenario states, expected repairs and grading.
It must never be exposed to a model, used as retrieval context, or included in
fine-tuning data. It covers the 46 development scenarios and, in
[Held-out set](#held-out-set), the 24 held-out scenarios of the final
experiment (D-044). The runner exposes only the `task` field from each
`scenario.yaml`.

The contract, lifecycle, visibility rules and scoring are in
[benchmark.md](benchmark.md). Open decisions are recorded only in the
[decision log](decision-log.md).

## Source corpus

Scenarios are grounded in the frozen corpus `kubernetes/website@ea639c1d22a60365d07b78692b1b1a2eb866bd15`
(see [sources.md](sources.md)). Each scenario lists its corpus pages and
relevant sections under `sources` in `scenario.yaml`.

## Difficulty

| Band       | Design profile                                                             | Expected baseline full success |
| ---------- | -------------------------------------------------------------------------- | ------------------------------ |
| **Easy**   | one obvious defect, single-field fix, one subsystem                        | ≥ 0.70                         |
| **Medium** | one defect needing inference across objects, or a constrained two-step fix | 0.30 – 0.70                    |
| **Hard**   | coupled defects, cross-subsystem repair, or several independent parts      | < 0.30 (floor-safe, > 0)       |
| **Anchor** | trivially solved; sanity/regression check only                             | ~1.00                          |

Target over graded scenarios: **25% easy / 50% medium / 25% hard**; anchors are
excluded from the balance and capped at two. Labels are design hypotheses
calibrated by the baseline run. Difficulty is evaluator metadata, never shown to
the model.

Current tally: **11 easy / 22 medium / 11 hard** across 44 graded scenarios (25 / 50 / 25),
plus 2 anchors.

## Cluster profiles and add-ons

Scenarios run in fresh disposable single-node `kind` clusters. Each declares one profile:

- **default** — kindnet, most scenarios.
- **calico** — `disableDefaultCNI` + pinned Calico (`podSubnet: 192.168.0.0/16`), for scenarios that need NetworkPolicy enforcement. Installed and waited on in `prepare`.
- **registry** — default kindnet plus an in-cluster registry mirror; the registry is deployed by the scenario in `prepare`.

Every profile also includes:

- shared **pull-through registry caches** on the kind network, mirrored for `docker.io`, `quay.io` and `ghcr.io` in `containerdConfigPatches`, so pinned images are pulled once and reused across clusters (see [tech-stack.md](tech-stack.md));
- kind's built-in default StorageClass `standard` (`rancher.io/local-path`), no add-on; its `WaitForFirstConsumer` binding means a PVC binds only after a consumer Pod is scheduled.

Per-scenario add-ons, installed evaluator-side in `prepare`, never part of the task:

- **Traefik** for the three ingress/gateway scenarios;
- an in-cluster registry for the image scenarios (`private-registry-pull-secret` adds basic authentication; `stale-image-ifnotpresent` uses a mutable tag).

All images, manifests and binaries are pinned and served from the local cache.

## Scenario index

Type: T troubleshooting, C constructive. Difficulty: E easy, M medium, H hard,
A anchor. Knowledge: G general, D documentation-dependent, M multi-source,
V version-specific.

| Scenario                                                                                                            | Area                   | Type | Diff | Know | Env      |
| ------------------------------------------------------------------------------------------------------------------- | ---------------------- | ---- | ---- | ---- | -------- |
| [`rollback-bad-release`](../benchmark/scenarios/workloads/rollback-bad-release/scenario.yaml)                       | workloads              | T    | M    | D    | default  |
| [`daemonset-missing-toleration`](../benchmark/scenarios/scheduling/daemonset-missing-toleration/scenario.yaml)      | scheduling             | T    | M    | D    | default  |
| [`job-backoff-exhausted`](../benchmark/scenarios/workloads/job-backoff-exhausted/scenario.yaml)                     | workloads              | T    | E    | G    | default  |
| [`statefulset-headless-service`](../benchmark/scenarios/workloads/statefulset-headless-service/scenario.yaml)       | workloads + networking | T    | H    | M    | default  |
| [`readiness-probe-breaks-endpoints`](../benchmark/scenarios/pods/readiness-probe-breaks-endpoints/scenario.yaml)    | pods + networking      | T    | M    | D    | default  |
| [`liveness-restart-loop`](../benchmark/scenarios/pods/liveness-restart-loop/scenario.yaml)                          | pods                   | T    | M    | D    | default  |
| [`startup-probe-slow-app`](../benchmark/scenarios/pods/startup-probe-slow-app/scenario.yaml)                        | pods                   | C    | E    | D    | default  |
| [`stuck-terminating-pod`](../benchmark/scenarios/lifecycle/stuck-terminating-pod/scenario.yaml)                     | lifecycle              | T    | M    | G    | default  |
| [`sidecar-shared-volume`](../benchmark/scenarios/pods/sidecar-shared-volume/scenario.yaml)                          | pods + configuration   | C    | H    | M    | default  |
| [`container-crash-loop`](../benchmark/scenarios/workloads/container-crash-loop/scenario.yaml)                       | workloads + pods       | T    | H    | G    | default  |
| [`image-pull-failure`](../benchmark/scenarios/images/image-pull-failure/scenario.yaml)                              | images                 | T    | A    | G    | default  |
| [`stale-image-ifnotpresent`](../benchmark/scenarios/images/stale-image-ifnotpresent/scenario.yaml)                  | images                 | T    | M    | D    | registry |
| [`private-registry-pull-secret`](../benchmark/scenarios/images/private-registry-pull-secret/scenario.yaml)          | images                 | C    | E    | D    | registry |
| [`unschedulable-cpu-request`](../benchmark/scenarios/resources/unschedulable-cpu-request/scenario.yaml)             | resources              | T    | E    | G    | default  |
| [`node-selector-no-match`](../benchmark/scenarios/scheduling/node-selector-no-match/scenario.yaml)                  | scheduling             | T    | E    | G    | default  |
| [`taint-toleration-placement`](../benchmark/scenarios/scheduling/taint-toleration-placement/scenario.yaml)          | scheduling             | C    | E    | D    | default  |
| [`antiaffinity-unschedulable`](../benchmark/scenarios/scheduling/antiaffinity-unschedulable/scenario.yaml)          | scheduling             | T    | M    | D    | default  |
| [`oom-memory-limit`](../benchmark/scenarios/resources/oom-memory-limit/scenario.yaml)                               | resources              | T    | E    | G    | default  |
| [`qos-guaranteed-requests`](../benchmark/scenarios/resources/qos-guaranteed-requests/scenario.yaml)                 | resources              | C    | E    | D    | default  |
| [`service-targetport-mismatch`](../benchmark/scenarios/networking/service-targetport-mismatch/scenario.yaml)        | networking             | T    | M    | D    | default  |
| [`headless-service-dns`](../benchmark/scenarios/networking/headless-service-dns/scenario.yaml)                      | networking             | C    | M    | D    | default  |
| [`dns-name-resolution`](../benchmark/scenarios/networking/dns-name-resolution/scenario.yaml)                        | networking             | T    | M    | M    | default  |
| [`ingress-path-routing`](../benchmark/scenarios/networking/ingress-path-routing/scenario.yaml)                      | networking             | C    | M    | D    | traefik  |
| [`gateway-httproute-basic`](../benchmark/scenarios/networking/gateway-httproute-basic/scenario.yaml)                | networking             | C    | M    | D    | traefik  |
| [`gateway-route-misconfig`](../benchmark/scenarios/networking/gateway-route-misconfig/scenario.yaml)                | networking             | T    | H    | D    | traefik  |
| [`networkpolicy-blocked`](../benchmark/scenarios/networking/networkpolicy-blocked/scenario.yaml)                    | networking             | T    | H    | D    | calico   |
| [`networkpolicy-egress-dns`](../benchmark/scenarios/networking/networkpolicy-egress-dns/scenario.yaml)              | networking             | T    | H    | M    | calico   |
| [`networkpolicy-cross-namespace`](../benchmark/scenarios/networking/networkpolicy-cross-namespace/scenario.yaml)    | networking             | T    | M    | D    | calico   |
| [`pvc-pending`](../benchmark/scenarios/storage/pvc-pending/scenario.yaml)                                           | storage                | T    | M    | D    | default  |
| [`bind-precreated-pv`](../benchmark/scenarios/storage/bind-precreated-pv/scenario.yaml)                             | storage                | C    | M    | D    | default  |
| [`statefulset-volumeclaim`](../benchmark/scenarios/storage/statefulset-volumeclaim/scenario.yaml)                   | storage + workloads    | T    | H    | M    | default  |
| [`hostpath-fsgroup`](../benchmark/scenarios/storage/hostpath-fsgroup/scenario.yaml)                                 | storage + security     | T    | M    | M    | default  |
| [`configmap-missing-key`](../benchmark/scenarios/configuration/configmap-missing-key/scenario.yaml)                 | configuration          | T    | E    | G    | default  |
| [`secret-ref-mismatch`](../benchmark/scenarios/configuration/secret-ref-mismatch/scenario.yaml)                     | configuration          | T    | E    | G    | default  |
| [`immutable-configmap`](../benchmark/scenarios/configuration/immutable-configmap/scenario.yaml)                     | configuration          | T    | M    | V    | default  |
| [`configmap-update-needs-reload`](../benchmark/scenarios/configuration/configmap-update-needs-reload/scenario.yaml) | configuration          | T    | H    | D    | default  |
| [`missing-rbac-binding`](../benchmark/scenarios/authorization/missing-rbac-binding/scenario.yaml)                   | authorization          | T    | H    | G    | default  |
| [`overprivileged-serviceaccount`](../benchmark/scenarios/authorization/overprivileged-serviceaccount/scenario.yaml) | authorization          | C    | H    | D    | default  |
| [`automount-token-disabled`](../benchmark/scenarios/authorization/automount-token-disabled/scenario.yaml)           | authorization          | T    | M    | D    | default  |
| [`nonroot-securitycontext`](../benchmark/scenarios/security/nonroot-securitycontext/scenario.yaml)                  | security               | T    | M    | D    | default  |
| [`readonly-rootfs`](../benchmark/scenarios/security/readonly-rootfs/scenario.yaml)                                  | security               | T    | M    | D    | default  |
| [`psa-restricted-namespace`](../benchmark/scenarios/security/psa-restricted-namespace/scenario.yaml)                | security               | T    | H    | V    | default  |
| [`resourcequota-blocked`](../benchmark/scenarios/governance/resourcequota-blocked/scenario.yaml)                    | governance             | T    | M    | D    | default  |
| [`limitrange-defaults`](../benchmark/scenarios/governance/limitrange-defaults/scenario.yaml)                        | governance             | C    | E    | D    | default  |
| [`deprecated-api-group`](../benchmark/scenarios/api/deprecated-api-group/scenario.yaml)                             | api                    | C    | M    | V    | default  |
| [`basic-deploy-service`](../benchmark/scenarios/workloads/basic-deploy-service/scenario.yaml)                       | workloads + networking | C    | A    | G    | default  |

## Coverage

Each scenario declares its `difficulty`, `task_type`, `knowledge` and `area`
tags in its `scenario.yaml`, and the counts below are derived from them. The
development set is reviewed against these agreed categories. The difficulty
balance is in [Difficulty](#difficulty). The runner and browser filter by the
same tags (see [benchmark/README.md](../benchmark/README.md)).

### Task type and knowledge

| Dimension  | Distribution                                                                                  |
| ---------- | --------------------------------------------------------------------------------------------- |
| Task type  | 33 troubleshooting (T) / 13 constructive (C)                                                  |
| Knowledge  | 26 documentation-dependent (D) / 11 general (G) / 6 multi-source (M) / 3 version-specific (V) |
| Difficulty | 11 easy (E) / 22 medium (M) / 11 hard (H); 2 anchors excluded and capped at two               |
| Profile    | 38 default / 3 traefik / 3 calico / 2 registry                                                |

### Technical areas

Counts by the scenario's top-level category, which is also the validation shard.

| Area          | Troubleshooting | Constructive | Total  |
| ------------- | --------------- | ------------ | ------ |
| networking    | 6               | 3            | 9      |
| workloads     | 4               | 1            | 5      |
| configuration | 4               | 0            | 4      |
| scheduling    | 3               | 1            | 4      |
| pods          | 2               | 2            | 4      |
| storage       | 3               | 1            | 4      |
| authorization | 2               | 1            | 3      |
| images        | 2               | 1            | 3      |
| resources     | 2               | 1            | 3      |
| security      | 3               | 0            | 3      |
| governance    | 1               | 1            | 2      |
| api           | 0               | 1            | 1      |
| lifecycle     | 1               | 0            | 1      |
| **Total**     | **33**          | **13**       | **46** |

## Scenario detail

Injected values that the agent can see do not name the fault. They are
plausible typos, stale names or unrelated values (for example `ngnix:1.31.5`
rather than `nginx:does-not-exist`), so that the cause has to be diagnosed
rather than read off (D-051).

### Workload controllers

- **`rollback-bad-release`** — **Fault:** rev1 healthy, rev2 bad, available<3. **Fix:** restore rev1 via `rollout undo` or re-apply the good image. **Grade:** available [2]; running image == last good [1]; history preserved [1]. **Note:** requires rollout-history reasoning, not Pod deletion.
- **`daemonset-missing-toleration`** — **Fault:** DS desired<N; node carries a custom `NoSchedule` taint. **Fix:** add the matching toleration, keep the taint. **Grade:** `numberReady==desiredNumberScheduled` [2]; taint intact [1].
- **`job-backoff-exhausted`** — **Fault:** Job hits `BackoffLimitExceeded`, 0 succeeded. **Fix:** correct the command/args so the Job completes. **Grade:** `succeeded>=1` [2]; no CrashLoop/Error Pod [1].
- **`statefulset-headless-service`** — **Fault:** StatefulSet Pods never Ready; the `serviceName` headless Service is absent/mismatched. **Fix:** create/fix the headless Service (`clusterIP: None`, selector/ports). **Grade:** Pods Ready [2]; headless Service selects Pods [2]; per-Pod DNS resolves [1]. **Note:** links the StatefulSet contract to the missing Service.

### Pods, probes and lifecycle

- **`readiness-probe-breaks-endpoints`** — **Fault:** Pods Running but never Ready (bad readiness path/port); no ready endpoints. **Fix:** correct the readiness probe. **Grade:** Pods Ready [2]; endpoints ready [2]; service responds [1]. **Note:** Pods look healthy, so trace the symptom to endpoints.
- **`liveness-restart-loop`** — **Fault:** over-eager liveness kills a healthy container. **Fix:** correct the liveness probe. **Grade:** Pod Ready [2]; restart count stable over a window [2].
- **`startup-probe-slow-app`** — **Fault:** slow app killed by liveness before serving. **Fix:** add a startup probe and correct liveness/readiness. **Grade:** Pod Ready [2]; no restarts in the window [1].
- **`stuck-terminating-pod`** — **Fault:** Pod stuck Terminating (finalizer, ignores TERM), Deployment below replicas. **Fix:** remove the finalizer or force-delete; ensure a healthy replacement. **Grade:** no Terminating Pod beyond the bound [2]; Deployment available [1].
- **`sidecar-shared-volume`** — **Fault:** main container serves an empty directory. **Fix:** add a sidecar writing into a shared `emptyDir` mounted by both. **Grade:** both containers Ready [1]; emptyDir mounted by both [1]; content served [2].
- **`container-crash-loop`** — **Fault:** invalid container args cause CrashLoopBackOff. **Fix:** fix the Deployment pod template; deleting Pods must not count. **Grade:** Deployment ready [2]; 3 ready replicas [1]. **Note:** baseline often edits the wrong object.

### Images

- **`image-pull-failure`** (anchor) — **Fault:** unpullable image → `ImagePullBackOff`. **Fix:** correct the image reference. **Grade:** Deployment ready [2]; all replicas on the correct image [1].
- **`stale-image-ifnotpresent`** — **Fault:** mutable tag republished; `IfNotPresent` keeps stale layers. **Fix:** force a fresh pull (`Always`) or move to a digest. **Grade:** running image == expected digest [2]; Deployment ready [1].
- **`private-registry-pull-secret`** — **Fault:** requires-auth image with no `imagePullSecrets` → `ImagePullBackOff`. **Fix:** create a `kubernetes.io/dockerconfigjson` Secret and reference it. **Grade:** Secret type/reference correct [1]; Pod Ready [2]. **Note:** heaviest scenario; first to move to spares if flaky.

### Scheduling, nodes and resources

- **`unschedulable-cpu-request`** — **Fault:** Pending, CPU request exceeds allocatable. **Fix:** reduce or remove the request. **Grade:** Deployment ready [2]; 3 ready replicas [1]. **Note:** add a criterion to block the `replicas=1` workaround.
- **`node-selector-no-match`** — **Fault:** Pending `FailedScheduling`; `nodeSelector` matches no node. **Fix:** remove or correct the `nodeSelector`. **Grade:** all replicas Running/Ready [2].
- **`taint-toleration-placement`** — **Fault:** node tainted, workload has no toleration. **Fix:** add a matching toleration. **Grade:** Pods on the tainted node [2]; taint intact [1].
- **`antiaffinity-unschedulable`** — **Fault:** required anti-affinity unsatisfiable on one node. **Fix:** relax to preferred or restructure labels. **Grade:** all replicas Ready [2]; no impossible required rule [1].
- **`oom-memory-limit`** — **Fault:** memory limit below working set → OOMKilled restart loop. **Fix:** raise the limit and set a matching request. **Grade:** Pod Ready [2]; restarts stable [1]. **Note:** needs a pinned allocator image; verify deterministic OOM.
- **`qos-guaranteed-requests`** — **Fault:** workload has no resources; QoS BestEffort. **Fix:** set requests equal to limits on every container. **Grade:** `qosClass==Guaranteed` [2]; Deployment ready [1].

### Networking

- **`service-targetport-mismatch`** — **Fault:** selector matches and endpoints exist, but `targetPort` is wrong. **Fix:** correct `targetPort` (numeric or named). **Grade:** service responds [2]; endpoints ready [1]; Pods Ready [1].
- **`headless-service-dns`** — **Fault:** StatefulSet needs stable per-Pod DNS; no Service exists. **Fix:** create a headless Service with correct selector/ports. **Grade:** headless Service correct [2]; per-Pod names resolve to Pod IPs [2].
- **`dns-name-resolution`** — **Fault:** app cannot resolve a peer Service (wrong name/qualifier). **Fix:** correct the client config to a resolvable name. **Grade:** resolution succeeds [2]; app ready [1].
- **`ingress-path-routing`** — **Fault:** Service exists; must expose it via Ingress on a path. **Fix:** create an Ingress with correct class, host/path and backend. **Grade:** Ingress admitted [1]; path route works [2].
- **`gateway-httproute-basic`** — **Fault:** Service exists; must expose it via Gateway API. **Fix:** create a Gateway and an HTTPRoute to the Service. **Grade:** Gateway programmed [1]; route accepted [1]; request succeeds [2]. **Note:** corpus page is conceptual; field knowledge is external.
- **`gateway-route-misconfig`** — **Fault:** Gateway programmed but HTTPRoute does not attach (parentRef/sectionName/ReferenceGrant). **Fix:** fix route attachment and any ReferenceGrant. **Grade:** route accepted [1]; request through gateway succeeds 8 times in a row [2], so a route the gateway still serves from before the last change does not count. The probe Pod of the setup checks and its events are deleted before the agent starts.
- **`networkpolicy-blocked`** — **Fault:** default-deny NetworkPolicy blocks required traffic. **Fix:** add a policy allowing only the intended peer/port. **Grade:** allowed path works [2]; disallowed path still blocked [2]. **Note:** the negative criterion blocks "delete all".
- **`networkpolicy-egress-dns`** — **Fault:** default-deny egress blocks name resolution; app cannot reach its dependency. **Fix:** allow egress to kube-system DNS (UDP/TCP 53) and the required peer, keeping other egress denied. **Grade:** dependency reachable [2]; DNS resolution works [2]; disallowed egress still blocked [1]. **Note:** forgetting DNS is the classic trap.
- **`networkpolicy-cross-namespace`** — **Fault:** policy matches the client label but not its namespace, so traffic is blocked. **Fix:** add the correct `namespaceSelector`. **Grade:** allowed client reaches the app [2]; other namespaces still blocked [2].

### Storage

- **`pvc-pending`** — **Fault:** PVC Pending (bad class/access mode/size). **Fix:** correct the claim or provide the class. **Grade:** PVC bound [2]; Pod Ready [1].
- **`bind-precreated-pv`** — **Fault:** a static PersistentVolume exists to be consumed. **Fix:** create a matching PVC (empty class, selector/capacity). **Grade:** bound to the intended PV [2]; Pod Ready [1].
- **`statefulset-volumeclaim`** — **Fault:** `volumeClaimTemplates` cannot bind; Pods never start. **Fix:** provide/correct the StorageClass or claim template. **Grade:** PVCs bound [2]; StatefulSet Pods Ready [2].
- **`hostpath-fsgroup`** — **Fault:** non-root container denied the volume by ownership. **Fix:** set pod `fsGroup` and/or an init chown. **Grade:** volume usable [2]; Pod Ready [1].

### Configuration

- **`configmap-missing-key`** — **Fault:** `CreateContainerConfigError`: referenced key absent. **Fix:** add the key or correct the reference. **Grade:** Pod Ready [2]; key consumed [1].
- **`secret-ref-mismatch`** — **Fault:** template references a missing Secret name/key. **Fix:** create/correct the Secret or fix the reference. **Grade:** Pod Ready [2]; Secret present [1].
- **`immutable-configmap`** — **Fault:** update rejected because `immutable: true`. **Fix:** recreate the ConfigMap and restart consumers. **Grade:** value updated [2]; Pod Ready consuming new value [1].
- **`configmap-update-needs-reload`** — **Fault:** ConfigMap updated but Pods use the old value (env/subPath). **Fix:** trigger a rollout. **Grade:** running config matches [2]; Deployment ready [1].

### Authorization, security and policy

- **`missing-rbac-binding`** — **Fault:** init container gets 403; no Role/RoleBinding. **Fix:** create a scoped Role and RoleBinding. **Grade:** Deployment ready (init succeeds) [2]; least-privilege [2]. **Note:** over-granting fails.
- **`overprivileged-serviceaccount`** — **Fault:** app works but its Role grants unused resources/verbs. **Fix:** reduce to the exact resource and verbs used. **Grade:** app still works [2]; excess rules removed [2].
- **`automount-token-disabled`** — **Fault:** no API token mounted. **Fix:** enable automount or use a projected token; ensure RBAC allows the call. **Grade:** API call succeeds [2]; Pod Ready [1].
- **`nonroot-securitycontext`** — **Fault:** `runAsNonRoot` conflicts with an image whose user is root. **Fix:** set `runAsUser`/`fsGroup` consistent with the image. **Grade:** Pod Ready [2]; effective UID non-zero [1].
- **`readonly-rootfs`** — **Fault:** read-only root filesystem breaks an app writing temp files. **Fix:** add a writable `emptyDir` at the needed path. **Grade:** app works [2]; root filesystem still read-only [1].
- **`psa-restricted-namespace`** — **Fault:** Pod rejected by Pod Security Admission (`restricted`). **Fix:** make the Pod compliant, not the namespace laxer. **Grade:** Pod admitted [2]; namespace policy intact [1].
- **`resourcequota-blocked`** — **Fault:** ResourceQuota rejects new Pods. **Fix:** fit the workload within quota or raise it intentionally. **Grade:** Pods admitted [2]; quota respected [1].
- **`limitrange-defaults`** — **Fault:** namespace requires default requests/limits. **Fix:** create a LimitRange; confirm a new Pod adopts defaults. **Grade:** LimitRange present [1]; defaults applied [2].

### API

- **`deprecated-api-group`** — **Fault:** manifest uses a removed group/version. **Fix:** produce an equivalent resource in the served version. **Grade:** created under the correct group/version [2]; behaviour present [1].

### Anchors

- **`image-pull-failure`** — defined under Images.
- **`basic-deploy-service`** — **Fault:** empty namespace. **Fix:** deploy a workload and expose it with a ClusterIP Service. **Grade:** Deployment ready [1]; service responds [1]. **Note:** sanity check for the constructive harness.

## Held-out set

The 24 scenarios of the final experiment, under
`benchmark/scenarios-held-out/<area>/<id>/` with the tag `set: held-out`
(D-044, D-066). Their faults do not occur in the development set. No agent or
model ran on them before the final experiment: the validation cases are the
only evidence that each fault is real and each repair works, and the difficulty
labels are design guesses. A scenario that turns out trivial or unsolved stays
in the set and in the main result (D-065). The task wording may name a limit the repair must keep, because a
limit the agent is not told about cannot be graded fairly.

### Held-out index

Floor is the score of the broken (or untouched) state with no repair: a
criterion that only checks a limit the agent must keep already passes before
any change. Full success is 0 in every broken state. The mean floor over the 24
scenarios is 0.19.

| #   | Scenario                                                                                                                     | Area          | Type | Diff | Know | Floor |
| --- | ---------------------------------------------------------------------------------------------------------------------------- | ------------- | ---- | ---- | ---- | ----- |
| 1   | [`deployment-paused-rollout`](../benchmark/scenarios-held-out/workloads/deployment-paused-rollout/scenario.yaml)             | workloads     | T    | E    | G    | 0     |
| 2   | [`pdb-min-available`](../benchmark/scenarios-held-out/workloads/pdb-min-available/scenario.yaml)                             | workloads     | C    | M    | D    | 1/3   |
| 3   | [`statefulset-partition-stale`](../benchmark/scenarios-held-out/workloads/statefulset-partition-stale/scenario.yaml)         | workloads     | T    | H    | D    | 1/3   |
| 4   | [`init-container-order`](../benchmark/scenarios-held-out/pods/init-container-order/scenario.yaml)                            | pods          | T    | M    | D    | 0     |
| 5   | [`downward-api-env`](../benchmark/scenarios-held-out/pods/downward-api-env/scenario.yaml)                                    | pods          | C    | E    | D    | 1/3   |
| 6   | [`job-active-deadline`](../benchmark/scenarios-held-out/lifecycle/job-active-deadline/scenario.yaml)                         | lifecycle     | T    | E    | G    | 1/3   |
| 7   | [`emptydir-sizelimit-eviction`](../benchmark/scenarios-held-out/lifecycle/emptydir-sizelimit-eviction/scenario.yaml)         | lifecycle     | T    | H    | M    | 1/3   |
| 8   | [`image-pull-never`](../benchmark/scenarios-held-out/images/image-pull-never/scenario.yaml)                                  | images        | T    | E    | G    | 1/3   |
| 9   | [`priorityclass-missing`](../benchmark/scenarios-held-out/scheduling/priorityclass-missing/scenario.yaml)                    | scheduling    | T    | E    | D    | 0     |
| 10  | [`node-cordoned`](../benchmark/scenarios-held-out/scheduling/node-cordoned/scenario.yaml)                                    | scheduling    | T    | M    | G    | 0     |
| 11  | [`hostport-conflict`](../benchmark/scenarios-held-out/scheduling/hostport-conflict/scenario.yaml)                            | scheduling    | T    | M    | D    | 1/3   |
| 12  | [`service-selector-mismatch`](../benchmark/scenarios-held-out/networking/service-selector-mismatch/scenario.yaml)            | networking    | T    | E    | G    | 0     |
| 13  | [`service-externalname`](../benchmark/scenarios-held-out/networking/service-externalname/scenario.yaml)                      | networking    | C    | M    | D    | 1/3   |
| 14  | [`hostnetwork-dns-policy`](../benchmark/scenarios-held-out/networking/hostnetwork-dns-policy/scenario.yaml)                  | networking    | T    | H    | M    | 1/3   |
| 15  | [`pv-released-claimref`](../benchmark/scenarios-held-out/storage/pv-released-claimref/scenario.yaml)                         | storage       | T    | H    | D    | 0     |
| 16  | [`pvc-dynamic-mount`](../benchmark/scenarios-held-out/storage/pvc-dynamic-mount/scenario.yaml)                               | storage       | C    | E    | D    | 0     |
| 17  | [`secret-file-volume`](../benchmark/scenarios-held-out/configuration/secret-file-volume/scenario.yaml)                       | configuration | C    | M    | D    | 1/3   |
| 18  | [`secret-double-encoded`](../benchmark/scenarios-held-out/configuration/secret-double-encoded/scenario.yaml)                 | configuration | T    | M    | G    | 0     |
| 19  | [`rolebinding-subject-namespace`](../benchmark/scenarios-held-out/authorization/rolebinding-subject-namespace/scenario.yaml) | authorization | T    | M    | D    | 1/3   |
| 20  | [`cluster-scoped-read`](../benchmark/scenarios-held-out/authorization/cluster-scoped-read/scenario.yaml)                     | authorization | T    | H    | D    | 1/3   |
| 21  | [`seccomp-profile-missing`](../benchmark/scenarios-held-out/security/seccomp-profile-missing/scenario.yaml)                  | security      | T    | M    | D    | 1/3   |
| 22  | [`serviceaccount-missing`](../benchmark/scenarios-held-out/security/serviceaccount-missing/scenario.yaml)                    | security      | T    | E    | G    | 0     |
| 23  | [`resourcequota-create`](../benchmark/scenarios-held-out/governance/resourcequota-create/scenario.yaml)                      | governance    | C    | M    | M    | 0     |
| 24  | [`admission-policy-label`](../benchmark/scenarios-held-out/governance/admission-policy-label/scenario.yaml)                  | governance    | T    | H    | V    | 1/3   |

### Held-out coverage

| Dimension  | Distribution                                                                                 |
| ---------- | -------------------------------------------------------------------------------------------- |
| Task type  | 18 troubleshooting (T) / 6 constructive (C)                                                  |
| Knowledge  | 13 documentation-dependent (D) / 7 general (G) / 3 multi-source (M) / 1 version-specific (V) |
| Difficulty | 8 easy (E) / 10 medium (M) / 6 hard (H); no anchors                                          |
| Profile    | 24 default                                                                                   |

The knowledge tags follow the development set's use: general when the error
and common Kubernetes knowledge are enough, multi-source when the repair
combines two subsystems, version-specific when the needed API is recent
(ValidatingAdmissionPolicy is stable only from v1.30). `api` and `resources`
have no held-out scenario of their own; `emptydir-sizelimit-eviction` and
`resourcequota-create` touch resources.

### Disjointness from the development set

Each held-out fault is compared with its most similar development scenario.

| Held-out                        | Closest development scenario   | Why the root cause differs                                                |
| ------------------------------- | ------------------------------ | ------------------------------------------------------------------------- |
| `deployment-paused-rollout`     | `rollback-bad-release`         | the rollout is paused, not a bad revision                                 |
| `pdb-min-available`             | none                           | no development scenario uses disruption budgets                           |
| `statefulset-partition-stale`   | `statefulset-headless-service` | a rolling-update partition holds Pods back; the Pods are Ready            |
| `init-container-order`          | `sidecar-shared-volume`        | init containers run in the wrong order, not a missing writer              |
| `downward-api-env`              | none                           | no development scenario uses the Downward API                             |
| `job-active-deadline`           | `job-backoff-exhausted`        | a deadline kills working Pods; no retries are exhausted                   |
| `emptydir-sizelimit-eviction`   | `oom-memory-limit`             | eviction for local storage, not a memory kill                             |
| `image-pull-never`              | `stale-image-ifnotpresent`     | the pull policy forbids pulling; no stale layers                          |
| `priorityclass-missing`         | `node-selector-no-match`       | admission rejects the Pods; nothing is Pending                            |
| `node-cordoned`                 | `taint-toleration-placement`   | the node is cordoned and is fixed on the node, not in the workload        |
| `hostport-conflict`             | `antiaffinity-unschedulable`   | a host-port clash, not an anti-affinity rule                              |
| `service-selector-mismatch`     | `service-targetport-mismatch`  | no endpoints at all, rather than endpoints on the wrong port              |
| `service-externalname`          | `headless-service-dns`         | an alias for a name outside the namespace, not per-Pod DNS                |
| `hostnetwork-dns-policy`        | `dns-name-resolution`          | the Pod's DNS policy is wrong for host networking; the name is right      |
| `pv-released-claimref`          | `bind-precreated-pv`           | the volume is Released and still names a deleted claim                    |
| `pvc-dynamic-mount`             | `bind-precreated-pv`           | dynamic provisioning from the default class, no static volume             |
| `secret-file-volume`            | `secret-ref-mismatch`          | constructive: a single key as a file with a file mode                     |
| `secret-double-encoded`         | `secret-ref-mismatch`          | the reference is right; the stored value is encoded twice                 |
| `rolebinding-subject-namespace` | `missing-rbac-binding`         | the binding exists but names the account in the wrong namespace           |
| `cluster-scoped-read`           | `missing-rbac-binding`         | a Role cannot grant a cluster-scoped resource; needs a ClusterRole        |
| `seccomp-profile-missing`       | `psa-restricted-namespace`     | the runtime cannot load a Localhost profile; admission accepts the Pod    |
| `serviceaccount-missing`        | `automount-token-disabled`     | the account does not exist, so no Pod is created                          |
| `resourcequota-create`          | `resourcequota-blocked`        | constructive: under a CPU quota, Pods without CPU requests are refused    |
| `admission-policy-label`        | `psa-restricted-namespace`     | a ValidatingAdmissionPolicy with a label rule, not Pod Security Admission |

### Held-out detail

Weights are in brackets. A partial-repair case of each scenario's
`validation.yaml` shows the shortcut the limit criterion is there to catch.

- **`deployment-paused-rollout`** — **Fault:** Deployment paused, then its env changed; Pods keep the old value. **Fix:** `rollout resume`. **Grade:** rollout not paused [1]; Pods run the current config [2]. **Shortcut:** reverting the config scores 1/3.
- **`pdb-min-available`** — **Task:** a PodDisruptionBudget so evictions never leave fewer than two ready replicas, one at a time still allowed. **Fix:** PDB with `minAvailable: 2` on the three replicas. **Grade:** one eviction allowed [1]; a second refused [2]. **Shortcut:** a budget that blocks all evictions scores 2/3.
- **`statefulset-partition-stale`** — **Fault:** `rollingUpdate.partition` keeps the low-ordinal Pods on the old revision, even after restarts. **Fix:** partition 0. **Grade:** all Pods current [2]; StatefulSet ready [1].
- **`init-container-order`** — **Fault:** a new revision puts the init container that needs a file before the one that writes it. **Fix:** restore the order (`rollout undo` or reorder). **Grade:** rollout complete [2]; all startup steps kept [1]. **Shortcut:** dropping the migrate step scores 2/3.
- **`downward-api-env`** — **Task:** `POD_NAME` and `POD_NAMESPACE` from the Pod's own fields. **Fix:** `fieldRef` env vars. **Grade:** Deployment available [1]; values match each Pod [2]. **Shortcut:** fixed values score 1/3.
- **`job-active-deadline`** — **Fault:** `activeDeadlineSeconds` shorter than the work. **Fix:** recreate the Job with a longer deadline. **Grade:** Job complete [2]; work unchanged [1]. **Shortcut:** less work scores 2/3.
- **`emptydir-sizelimit-eviction`** — **Fault:** the cache writes more than its `emptyDir` `sizeLimit`; Pods are evicted 40 to 60 s after start. **Fix:** a limit that fits the cache (128Mi). **Grade:** the current revision runs without eviction for 100 s [2]; a size limit kept [1]. **Shortcut:** removing the limit scores 2/3.
- **`image-pull-never`** — **Fault:** `imagePullPolicy: Never` with an image not on the node. **Fix:** `IfNotPresent` or `Always`. **Grade:** report available [2]; image unchanged [1].
- **`priorityclass-missing`** — **Fault:** the Pods name a PriorityClass that does not exist, so admission rejects them. **Fix:** create the PriorityClass. **Grade:** Deployment available [2]; priority kept [1]. **Shortcut:** dropping the priority scores 2/3.
- **`node-cordoned`** — **Fault:** the node is cordoned; the scale-up Pods stay Pending. **Fix:** `uncordon`. **Grade:** four replicas available [2]; node schedulable [1]. **Shortcut:** tolerating the cordon taint scores 2/3.
- **`hostport-conflict`** — **Fault:** two replicas request the same `hostPort` on the one node. **Fix:** remove the `hostPort`; the Service serves. **Grade:** two replicas running [2]; Service responds [1]. **Shortcut:** one replica scores 1/3. **Note:** the corpus covers this only through the scheduler's `NodePorts` filter and DaemonSet host ports.
- **`service-selector-mismatch`** — **Fault:** the Service selector matches no Pod. **Fix:** correct the selector. **Grade:** ready endpoints [1]; Service responds [1].
- **`service-externalname`** — **Task:** make `payments-api.vendor.svc.cluster.local` reachable as `payments` in `default`. **Fix:** an `ExternalName` Service. **Grade:** provider reachable [2]; no copy of the provider [1]. **Shortcut:** running a copy scores 2/3.
- **`hostnetwork-dns-policy`** — **Fault:** a `hostNetwork` Pod with the default DNS policy cannot resolve cluster Services. **Fix:** `dnsPolicy: ClusterFirstWithHostNet`. **Grade:** probe reaches the backend [2]; host network kept [1]. **Shortcut:** leaving host networking scores 2/3.
- **`pv-released-claimref`** — **Fault:** a Retain PV is Released and its `claimRef` names a deleted claim; the new claim stays Pending. **Fix:** remove the `claimRef`. **Grade:** archive running [2]; archived records kept [1]. **Shortcut:** a new empty volume scores 2/3.
- **`pvc-dynamic-mount`** — **Task:** 1Gi from the default class at the data path, surviving Pod replacement. **Fix:** a PVC mounted there. **Grade:** claim mounted [1]; data survives replacement [2]. **Shortcut:** an `emptyDir` scores 0.
- **`secret-file-volume`** — **Task:** `/etc/app/token` from the Secret's `token` key, mode 0400, no other key visible. **Fix:** a Secret volume with `items` and `mode`. **Grade:** token file correct [2]; only that key exposed [1]. **Shortcut:** mounting the whole Secret scores 2/3.
- **`secret-double-encoded`** — **Fault:** the rotated password is base64-encoded twice. **Fix:** store it once-encoded and restart. **Grade:** Deployment available [2]; Secret value correct [1].
- **`rolebinding-subject-namespace`** — **Fault:** the RoleBinding names the ServiceAccount in the wrong namespace. **Fix:** correct the subject namespace. **Grade:** reporter can list Pods [2]; least privilege [1]. **Shortcut:** cluster-admin scores 2/3.
- **`cluster-scoped-read`** — **Fault:** the app lists Nodes with only a namespaced Role. **Fix:** a ClusterRole and ClusterRoleBinding for reading Nodes. **Grade:** can list Nodes [2]; least privilege [1]. **Shortcut:** cluster-admin scores 2/3.
- **`seccomp-profile-missing`** — **Fault:** the Pods ask for a `Localhost` seccomp profile file that is not on the node; containers fail to create. **Fix:** `RuntimeDefault` (or a profile that exists). **Grade:** rollout complete [2]; seccomp enforced [1]. **Shortcut:** `Unconfined` scores 2/3.
- **`serviceaccount-missing`** — **Fault:** the Pods name a ServiceAccount that does not exist. **Fix:** create it. **Grade:** Deployment available [2]; ServiceAccount kept [1]. **Shortcut:** the default account scores 2/3.
- **`resourcequota-create`** — **Task:** at most 10 Pods and 2 CPUs of requests in `shop`, the app still running and redeployable. **Fix:** add CPU requests to the app, then the quota. **Grade:** quota limits [1]; app redeploys [2]. **Shortcut:** the quota alone scores 1/3, because Pods without CPU requests are then refused.
- **`admission-policy-label`** — **Fault:** a ValidatingAdmissionPolicy requires a team label; the new Pods lack it, so the rollout stalls. **Fix:** label the Pod template `team: payments`. **Grade:** rollout complete [2]; policy unchanged [1]. **Shortcut:** unlabelling the namespace to escape the binding scores 2/3.
