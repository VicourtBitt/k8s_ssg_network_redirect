"""Controller loop: probe the CMS, decide, and move traffic.

Usage: python -m failover.main
"""
import logging
import sys
import time

from failover.config import load_settings
from failover.k8s_ops import StorefrontCluster, load_kube_config
from failover.policy import Action, State, is_armed, observe, switched
from failover.probe import probe

log = logging.getLogger("failover")


def fail_over(cluster, settings, last_probe):
    reason = f"CMS unhealthy {settings.failure_threshold}x in a row (last: {last_probe.status or last_probe.detail})"
    log.warning("failing over: %s", reason)
    cluster.scale_fallback(settings.fallback_active_replicas,
                           regenerate=settings.regenerate_on_failover)
    if not cluster.wait_for_fallback(settings.fallback_ready_timeout):
        log.error("fallback site not ready after %ss; traffic stays on CMS",
                  settings.fallback_ready_timeout)
        cluster.record_event("FallbackNotReady", "fallback site did not become ready", "Warning")
        return False
    cluster.route_traffic_to(settings.fallback_role, reason)
    log.warning("traffic now served by the static fallback site")
    return True


def fail_back(cluster, settings):
    reason = f"CMS healthy {settings.recovery_threshold}x in a row"
    log.info("failing back: %s", reason)
    cluster.route_traffic_to(settings.primary_role, reason)
    cluster.scale_fallback(settings.fallback_standby_replicas)
    log.info("traffic back on the CMS")
    return True


def initial_state(cluster, settings):
    """Derive state from the cluster so the controller is restart-safe."""
    role = cluster.active_role()
    log.info("service %s currently routes to role=%s", settings.service_name, role)
    return State(on_fallback=(role == settings.fallback_role))


def step(state, cluster, settings, result):
    """Process one probe result; returns the next state."""
    state, action = observe(state, result.healthy,
                            settings.failure_threshold, settings.recovery_threshold)
    if action is Action.FAIL_OVER and fail_over(cluster, settings, result):
        return switched(on_fallback=True)
    if action is Action.FAIL_BACK and fail_back(cluster, settings):
        return switched(on_fallback=False)
    return state


def run(settings):
    load_kube_config()
    cluster = StorefrontCluster(settings)
    state = initial_state(cluster, settings)
    started_at = time.monotonic()
    seen_healthy = state.on_fallback
    while True:
        result = probe(settings.probe_url, settings.probe_timeout)
        seen_healthy = seen_healthy or result.healthy
        if not result.healthy:
            log.info("probe failed: status=%s detail=%s", result.status, result.detail)
        if is_armed(seen_healthy, time.monotonic() - started_at, settings.startup_grace_seconds):
            state = step(state, cluster, settings, result)
        time.sleep(settings.probe_interval)


def main():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    run(load_settings())
    return 0


if __name__ == "__main__":
    sys.exit(main())
