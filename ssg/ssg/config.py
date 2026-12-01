"""Generator settings, read from environment variables."""
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    elasticsearch_url: str
    elasticsearch_index: str
    max_products: int
    output_dir: Path
    site_name: str
    alt_channel_label: str
    alt_channel_url: str
    support_email: str
    es_wait_seconds: float


def load_settings(env=None):
    env = os.environ if env is None else env
    return Settings(
        elasticsearch_url=env.get("ELASTICSEARCH_URL", "http://localhost:9200"),
        elasticsearch_index=env.get("ELASTICSEARCH_INDEX", "products"),
        max_products=int(env.get("SSG_MAX_PRODUCTS", "1000")),
        output_dir=Path(env.get("SSG_OUTPUT_DIR", "public")),
        site_name=env.get("SITE_NAME", "Storefront"),
        alt_channel_label=env.get("ALT_CHANNEL_LABEL", "Buy on WhatsApp"),
        # "{product}" is replaced by the URL-encoded product name.
        alt_channel_url=env.get(
            "ALT_CHANNEL_URL", "https://wa.me/5500000000000?text=I%20want%20to%20buy%20{product}"
        ),
        support_email=env.get("SUPPORT_EMAIL", "support@example.com"),
        es_wait_seconds=float(env.get("SSG_ES_WAIT_SECONDS", "120")),
    )
