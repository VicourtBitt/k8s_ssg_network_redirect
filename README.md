# k8s_ssg_network_redirect

POC: when a CMS starts answering **HTTP 500**, Kubernetes moves all
storefront traffic to a **static maintenance catalog** generated from
**Elasticsearch**. Customers can still browse products and buy through
another sales channel (WhatsApp, marketplace, phone...). The development
team gets time to fix the CMS instead of being pulled into an emergency.

```mermaid
flowchart LR
    U[Customer] --> S[Service storefront<br/>NodePort / Ingress]
    S -- "selector role=cms" --> CMS[CMS pods]
    S -. "selector role=fallback" .-> FB[fallback-site pods<br/>nginx + static HTML]
    CTRL[failover-controller] -- "probes GET /" --> CMSSVC[Service cms] --> CMS
    CTRL -- "patches selector<br/>scales fallback" --> S
    CMS -- "catalog-sync (publish hook)" --> ES[(Elasticsearch)]
    ES -- "SSG init container<br/>builds HTML" --> FB
```

## How it works

1. **CMS → Elasticsearch.** The CMS publishes its catalog to an ES index
   (`catalog-sync` Job, standing in for the CMS publish hook). ES is the
   copy of the product data that stays readable when the CMS is down.
2. **Synthetic probe.** `failover-controller` requests a real CMS page
   (`GET http://cms:8000/`) every 2s. Any `5xx`, timeout or connection error
   counts as a failure. The CMS's own `/healthz` and K8s readiness probes stay
   green during these outages, which is the gap this project covers (see
   *Scenarios*).
3. **Fail over** after `FAILURE_THRESHOLD` (3) failures in a row:
   - scale `fallback-site` from 0 to 2 replicas. Its init container runs
     the **SSG**, which queries ES and renders `index.html` and
     `products/<slug>.html` (same URLs as the CMS, so deep links keep working);
   - wait until those pods are Ready;
   - patch the public `storefront` Service selector from
     `storefront.io/role: cms` to `storefront.io/role: fallback`.
     NodePort, LoadBalancer and Ingress all follow the Service, so no proxy
     has to be reconfigured.
4. **Fail back** after `RECOVERY_THRESHOLD` (5) healthy probes in a row: put the
   selector back on the CMS and scale the fallback down to standby.

Every switch is recorded as a Kubernetes Event and in annotations on the
Service (`storefront.io/active-role`, `switched-at`, `switch-reason`):

```
$ kubectl -n storefront get events --field-selector involvedObject.name=storefront
REASON             MESSAGE
RoutedToFallback   CMS unhealthy 3x in a row (last: 500)
RoutedToCms        CMS healthy 5x in a row
```

## Repository layout

| Path | What it is |
|---|---|
| `cms/` | Mock CMS (Flask). Storefront pages, `/admin/fault` to inject 500s, `cms.search_sync` to index the catalog into ES |
| `ssg/` | Static site generator (Jinja2). Reads ES and writes the maintenance catalog |
| `controller/` | Failover controller (Python, `kubernetes` client). `policy.py` holds the decision logic with no I/O |
| `k8s/` | Kustomize manifests: ES, CMS, fallback site, public Service, controller + RBAC |
| `scripts/` | `kind-up.sh`, `build-images.sh`, `fault.sh`, `watch.sh` |
| `tests/` | Unit tests (pytest) |

## Quick start (kind)

Requirements: Docker, [kind](https://kind.sigs.k8s.io/), kubectl.

```bash
scripts/kind-up.sh          # cluster + images + deploy; storefront on http://localhost:8080
scripts/watch.sh            # terminal 1: what a customer gets, once per second
scripts/fault.sh on "db pool exhausted"   # terminal 2: break the CMS
scripts/fault.sh off                      # ...and fix it
```

Sample `watch.sh` output from a run (counts collapsed):

```
 3x 10:15:14  HTTP 200  served-by=cms       cms
 8x 10:15:17  HTTP 500  served-by=cms       cms              <- outage, detection + SSG build
16x 10:15:26  HTTP 200  served-by=fallback  static-fallback  <- customers on the static catalog
10x 10:15:43  HTTP 200  served-by=cms       cms              <- CMS recovered, traffic back
```

On any other cluster: build/push the three images, adjust the `image:`
fields (or use a kustomize `images:` override), then `kubectl apply -k k8s`.

## Scenarios

| Scenario | How to trigger | What K8s sees alone | Result |
|---|---|---|---|
| Overload / crash | `scripts/fault.sh on` | pod Ready, liveness OK | failover in ~6s + SSG build |
| Core parameter removed | `scripts/fault.sh unset-config` (drops `CMS_DATABASE_URL` and restarts the CMS) | new pod **Ready 1/1** while every page is 500 | failover |
| Flaky CMS | `FAULT_MODE=random`, `FAULT_RATE=0.2` in `cms-config` | — | no failover unless 3 failures in a row (no flapping) |
| Periodic outage | `FAULT_MODE=scheduled`, `FAULT_HEALTHY_SECONDS` / `FAULT_FAILING_SECONDS` | — | fail over / fail back cycles |
| CMS pod gone | `kubectl -n storefront scale deploy/cms --replicas=0` | no endpoints | failover (connection errors count) |

## Configuration

Controller (`failover-config` ConfigMap):

| Variable | Default | Meaning |
|---|---|---|
| `PROBE_URL` | `http://cms:8000/` | Real page to probe, not a health endpoint |
| `PROBE_INTERVAL_SECONDS` / `PROBE_TIMEOUT_SECONDS` | `2` / `3` | Probe cadence |
| `FAILURE_THRESHOLD` | `3` | Consecutive failures before failing over |
| `RECOVERY_THRESHOLD` | `5` | Consecutive successes before failing back |
| `FALLBACK_ACTIVE_REPLICAS` | `2` | Fallback replicas while serving traffic |
| `FALLBACK_STANDBY_REPLICAS` | `0` | `0` = cold standby (site built at failover time, freshest data); `1` = warm standby |
| `REGENERATE_ON_FAILOVER` | `true` | Roll fallback pods on failover so the SSG reads the current ES index. Set `false` with a warm standby to switch instantly |
| `FALLBACK_READY_TIMEOUT_SECONDS` | `180` | If the fallback is not ready in time, traffic stays on the CMS |
| `STARTUP_GRACE_SECONDS` | `60` | After a controller restart, ignore failures until the CMS has been seen healthy or this time has passed |

Fallback site (`fallback-config` ConfigMap): `SITE_NAME`, `ALT_CHANNEL_LABEL`,
`ALT_CHANNEL_URL` (`{product}` is replaced by the URL-encoded product name),
`SUPPORT_EMAIL`, `ELASTICSEARCH_URL`, `ELASTICSEARCH_INDEX`.

## Design notes

- **Why patch the Service selector?** The selector is the one switch every
  entry point already follows (Ingress, Gateway, NodePort, LB). The change is
  atomic and easy to read (`kubectl get svc storefront -o yaml`), and an
  operator can revert it with one command.
- **Why not readiness probes only?** If the CMS's readiness probe failed, K8s
  would only remove the pods from the Service and customers would get 503s.
  Nothing would send them anywhere useful. The probe is also usually shallow,
  as the "core parameter removed" scenario shows.
- **Restart-safe controller.** State is read back from the Service selector at
  startup. The controller can be killed at any time.
- **Least privilege.** The Role can only `get/patch` the `storefront` Service
  and the `fallback-site` Deployment, and `create` Events.

## Production gaps (out of POC scope)

- Run a highly available ES (ECK or a managed service) with security on. This
  POC runs single-node with security disabled.
- If ES is also down, the SSG cannot build. Keep the last generated site
  (object storage / PVC) as a second-level fallback.
- The controller is single-replica. Add leader election (`coordination.k8s.io` Lease) before running it HA.
- For SEO, think about whether the fallback should return `503` with
  `Retry-After`. It currently returns `200` with `X-Storefront-Mode: static-fallback`.
- Probe from several vantage points (in-cluster and external) and export
  metrics/alerts (Prometheus) so the team is paged while customers are on the
  fallback.

## Development

```bash
pip install -r requirements-dev.txt
pytest
```
