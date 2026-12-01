"""Runtime settings for the mock CMS, read from environment variables."""
import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CATALOG = Path(__file__).resolve().parent.parent / "data" / "products.json"

# Settings a real CMS cannot render pages without. Removing one of them
# (e.g. `kubectl set env deploy/cms CMS_DATABASE_URL-`) reproduces the
# "core parameter removed" class of 500 errors.
CORE_SETTINGS = ("CMS_DATABASE_URL", "CMS_SITE_NAME")


@dataclass(frozen=True)
class Settings:
    site_name: str
    catalog_path: Path
    missing_core_settings: tuple
    fault_mode: str
    fault_rate: float
    fault_healthy_seconds: float
    fault_failing_seconds: float
    elasticsearch_url: str
    elasticsearch_index: str


def load_settings(env=None):
    env = os.environ if env is None else env
    missing = tuple(name for name in CORE_SETTINGS if not env.get(name))
    return Settings(
        site_name=env.get("CMS_SITE_NAME", "Storefront"),
        catalog_path=Path(env.get("CMS_CATALOG_PATH", str(DEFAULT_CATALOG))),
        missing_core_settings=missing,
        fault_mode=env.get("FAULT_MODE", "none"),
        fault_rate=float(env.get("FAULT_RATE", "0.2")),
        fault_healthy_seconds=float(env.get("FAULT_HEALTHY_SECONDS", "60")),
        fault_failing_seconds=float(env.get("FAULT_FAILING_SECONDS", "30")),
        elasticsearch_url=env.get("ELASTICSEARCH_URL", "http://localhost:9200"),
        elasticsearch_index=env.get("ELASTICSEARCH_INDEX", "products"),
    )
