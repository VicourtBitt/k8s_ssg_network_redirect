from types import SimpleNamespace

from failover.config import load_settings
from failover.k8s_ops import StorefrontCluster, deployment_rolled_out
from failover.main import step
from failover.policy import State
from failover.probe import ProbeResult

SETTINGS = load_settings({"FAILURE_THRESHOLD": "2", "RECOVERY_THRESHOLD": "2",
                          "FALLBACK_READY_TIMEOUT_SECONDS": "1"})
DOWN = ProbeResult(healthy=False, status=500, detail="Internal Server Error")
UP = ProbeResult(healthy=True, status=200, detail="OK")


class FakeCluster:
    def __init__(self, fallback_ready=True):
        self.calls = []
        self._ready = fallback_ready

    def scale_fallback(self, replicas, regenerate=False):
        self.calls.append(("scale", replicas, regenerate))

    def wait_for_fallback(self, timeout):
        return self._ready

    def route_traffic_to(self, role, reason):
        self.calls.append(("route", role))

    def record_event(self, reason, message, event_type="Normal"):
        self.calls.append(("event", reason))


def run_steps(cluster, state, results):
    for result in results:
        state = step(state, cluster, SETTINGS, result)
    return state


def test_failover_scales_then_routes_to_fallback():
    cluster = FakeCluster()
    state = run_steps(cluster, State(on_fallback=False), [DOWN, DOWN])
    assert state == State(on_fallback=True)
    assert cluster.calls == [("scale", 2, True), ("route", "fallback")]


def test_traffic_stays_on_cms_when_fallback_never_ready():
    cluster = FakeCluster(fallback_ready=False)
    state = run_steps(cluster, State(on_fallback=False), [DOWN, DOWN])
    assert not state.on_fallback
    assert ("route", "fallback") not in cluster.calls


def test_failback_routes_to_cms_then_scales_down():
    cluster = FakeCluster()
    state = run_steps(cluster, State(on_fallback=True), [UP, UP])
    assert state == State(on_fallback=False)
    assert cluster.calls == [("route", "cms"), ("scale", 0, False)]


def make_deployment(replicas, updated, ready, total, generation=2, observed=2):
    return SimpleNamespace(
        spec=SimpleNamespace(replicas=replicas),
        metadata=SimpleNamespace(generation=generation),
        status=SimpleNamespace(updated_replicas=updated, ready_replicas=ready,
                               replicas=total, observed_generation=observed),
    )


def test_deployment_rolled_out():
    assert deployment_rolled_out(make_deployment(2, 2, 2, 2))
    assert not deployment_rolled_out(make_deployment(0, 0, 0, 0))
    assert not deployment_rolled_out(make_deployment(2, 2, 1, 2))
    assert not deployment_rolled_out(make_deployment(2, 2, 2, 3))   # old pods still terminating
    assert not deployment_rolled_out(make_deployment(2, 2, 2, 2, observed=1))


class RecordingCoreApi:
    def __init__(self):
        self.patches = []

    def patch_namespaced_service(self, name, namespace, body):
        self.patches.append((name, namespace, body))

    def create_namespaced_event(self, namespace, event):
        pass


def test_route_traffic_patches_service_selector():
    core = RecordingCoreApi()
    cluster = StorefrontCluster(SETTINGS, core_api=core, apps_api=object())
    cluster.route_traffic_to("fallback", "test")
    name, namespace, body = core.patches[0]
    assert (name, namespace) == ("storefront", "storefront")
    assert body["spec"]["selector"] == {"storefront.io/role": "fallback"}
    assert body["metadata"]["annotations"]["storefront.io/active-role"] == "fallback"
