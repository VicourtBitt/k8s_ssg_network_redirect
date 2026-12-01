"""Publish the CMS catalog into Elasticsearch.

In a real deployment this is the CMS "on publish" hook / indexer. The
fallback static site is generated from this index, so it must keep
working even when the CMS itself is down.

Usage: python -m cms.search_sync
"""
import json
import sys
import time

import requests

from cms.catalog import load_products
from cms.config import load_settings

INDEX_MAPPING = {
    "mappings": {
        "properties": {
            "slug": {"type": "keyword"},
            "name": {"type": "text", "fields": {"raw": {"type": "keyword"}}},
            "category": {"type": "keyword"},
            "description": {"type": "text"},
            "price": {"type": "scaled_float", "scaling_factor": 100},
            "currency": {"type": "keyword"},
            "stock": {"type": "integer"},
            "image_url": {"type": "keyword", "index": False},
        }
    }
}


def wait_for_elasticsearch(base_url, timeout_seconds=180, interval=3.0):
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            response = requests.get(f"{base_url}/_cluster/health", timeout=5)
            if response.ok and response.json().get("status") in ("green", "yellow"):
                return
        except requests.RequestException:
            pass
        time.sleep(interval)
    raise TimeoutError(f"Elasticsearch at {base_url} not ready after {timeout_seconds}s")


def ensure_index(base_url, index):
    response = requests.head(f"{base_url}/{index}", timeout=10)
    if response.status_code == 404:
        requests.put(f"{base_url}/{index}", json=INDEX_MAPPING, timeout=10).raise_for_status()


def build_bulk_body(index, products):
    lines = []
    for product in products:
        lines.append(json.dumps({"index": {"_index": index, "_id": product["slug"]}}))
        lines.append(json.dumps(product))
    return "\n".join(lines) + "\n"


def bulk_index(base_url, index, products):
    response = requests.post(
        f"{base_url}/_bulk?refresh=true",
        data=build_bulk_body(index, products),
        headers={"Content-Type": "application/x-ndjson"},
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("errors"):
        raise RuntimeError(f"bulk indexing reported errors: {payload}")
    return len(products)


def main():
    settings = load_settings()
    products = load_products(settings.catalog_path)
    wait_for_elasticsearch(settings.elasticsearch_url)
    ensure_index(settings.elasticsearch_url, settings.elasticsearch_index)
    count = bulk_index(settings.elasticsearch_url, settings.elasticsearch_index, products)
    print(f"indexed {count} products into {settings.elasticsearch_index}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
