"""Kubernetes operations used by the controller.

Traffic is redirected by re-pointing the public `storefront` Service's
selector from the CMS pods to the fallback pods. Ingress, NodePort and
LoadBalancer setups all follow the Service, so no proxy reconfiguration
is needed.
"""
import time
from datetime import datetime, timezone

from kubernetes import client, config
from kubernetes.client.rest import ApiException

ANNOTATION_PREFIX = "storefront.io"


def load_kube_config():
    try:
        config.load_incluster_config()
    except config.ConfigException:
        config.load_kube_config()


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class StorefrontCluster:
    def __init__(self, settings, core_api=None, apps_api=None, sleep=time.sleep):
        self.settings = settings
        self.core = core_api or client.CoreV1Api()
        self.apps = apps_api or client.AppsV1Api()
        self._sleep = sleep

    # -- reads -----------------------------------------------------------

    def active_role(self):
        service = self.core.read_namespaced_service(self.settings.service_name,
                                                    self.settings.namespace)
        return (service.spec.selector or {}).get(self.settings.role_label)

    def fallback_ready(self):
        deployment = self.apps.read_namespaced_deployment(self.settings.fallback_deployment,
                                                          self.settings.namespace)
        return deployment_rolled_out(deployment)

    # -- writes ----------------------------------------------------------

    def route_traffic_to(self, role, reason):
        body = {
            "metadata": {"annotations": {
                f"{ANNOTATION_PREFIX}/active-role": role,
                f"{ANNOTATION_PREFIX}/switched-at": utc_now(),
                f"{ANNOTATION_PREFIX}/switch-reason": reason,
            }},
            "spec": {"selector": {self.settings.role_label: role}},
        }
        self.core.patch_namespaced_service(self.settings.service_name,
                                           self.settings.namespace, body)
        self.record_event(reason=f"RoutedTo{role.capitalize()}", message=reason)

    def scale_fallback(self, replicas, regenerate=False):
        body = {"spec": {"replicas": replicas}}
        if regenerate:
            # Changing a pod-template annotation rolls new pods, so the SSG
            # init container rebuilds the site from the current ES index.
            body["spec"]["template"] = {"metadata": {"annotations": {
                f"{ANNOTATION_PREFIX}/generated-for": utc_now(),
            }}}
        self.apps.patch_namespaced_deployment(self.settings.fallback_deployment,
                                              self.settings.namespace, body)

    def wait_for_fallback(self, timeout, interval=2.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.fallback_ready():
                return True
            self._sleep(interval)
        return False

    def record_event(self, reason, message, event_type="Normal"):
        """Best-effort Kubernetes Event so `kubectl get events` shows switches."""
        now = datetime.now(timezone.utc)
        event = client.CoreV1Event(
            metadata=client.V1ObjectMeta(generate_name=f"{self.settings.service_name}-failover-"),
            involved_object=client.V1ObjectReference(
                kind="Service", name=self.settings.service_name,
                namespace=self.settings.namespace, api_version="v1"),
            reason=reason,
            message=message,
            type=event_type,
            first_timestamp=now,
            last_timestamp=now,
            count=1,
            source=client.V1EventSource(component="storefront-failover"),
        )
        try:
            self.core.create_namespaced_event(self.settings.namespace, event)
        except ApiException:
            pass


def deployment_rolled_out(deployment):
    """True when the latest spec is fully rolled out with at least one ready pod."""
    spec_replicas = deployment.spec.replicas or 0
    status = deployment.status
    if spec_replicas == 0:
        return False
    if (status.observed_generation or 0) < (deployment.metadata.generation or 0):
        return False
    updated = status.updated_replicas or 0
    ready = status.ready_replicas or 0
    total = status.replicas or 0
    return updated >= spec_replicas and ready >= spec_replicas and total == updated
