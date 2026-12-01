"""Controller settings, read from environment variables."""
import os
from dataclasses import dataclass


def _as_bool(value):
    return str(value).strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    namespace: str
    probe_url: str
    probe_timeout: float
    probe_interval: float
    failure_threshold: int
    recovery_threshold: int
    service_name: str
    role_label: str
    primary_role: str
    fallback_role: str
    fallback_deployment: str
    fallback_active_replicas: int
    fallback_standby_replicas: int
    fallback_ready_timeout: float
    regenerate_on_failover: bool
    startup_grace_seconds: float


def load_settings(env=None):
    env = os.environ if env is None else env
    return Settings(
        namespace=env.get("NAMESPACE", "storefront"),
        probe_url=env.get("PROBE_URL", "http://cms:8000/"),
        probe_timeout=float(env.get("PROBE_TIMEOUT_SECONDS", "3")),
        probe_interval=float(env.get("PROBE_INTERVAL_SECONDS", "2")),
        failure_threshold=int(env.get("FAILURE_THRESHOLD", "3")),
        recovery_threshold=int(env.get("RECOVERY_THRESHOLD", "5")),
        service_name=env.get("SERVICE_NAME", "storefront"),
        role_label=env.get("ROLE_LABEL", "storefront.io/role"),
        primary_role=env.get("PRIMARY_ROLE", "cms"),
        fallback_role=env.get("FALLBACK_ROLE", "fallback"),
        fallback_deployment=env.get("FALLBACK_DEPLOYMENT", "fallback-site"),
        fallback_active_replicas=int(env.get("FALLBACK_ACTIVE_REPLICAS", "2")),
        fallback_standby_replicas=int(env.get("FALLBACK_STANDBY_REPLICAS", "0")),
        fallback_ready_timeout=float(env.get("FALLBACK_READY_TIMEOUT_SECONDS", "180")),
        regenerate_on_failover=_as_bool(env.get("REGENERATE_ON_FAILOVER", "true")),
        startup_grace_seconds=float(env.get("STARTUP_GRACE_SECONDS", "60")),
    )
