"""Read product documents from Elasticsearch."""
import time

import requests


def wait_for_index(base_url, index, timeout_seconds, interval=2.0):
    deadline = time.monotonic() + timeout_seconds
    last_error = None
    while time.monotonic() < deadline:
        try:
            response = requests.get(f"{base_url}/{index}/_count", timeout=5)
            if response.ok:
                return
            last_error = f"HTTP {response.status_code}"
        except requests.RequestException as exc:
            last_error = str(exc)
        time.sleep(interval)
    raise TimeoutError(f"index {index} at {base_url} unavailable: {last_error}")


def fetch_products(base_url, index, limit):
    query = {
        "size": limit,
        "sort": [{"name.raw": "asc"}],
        "query": {"match_all": {}},
    }
    response = requests.post(f"{base_url}/{index}/_search", json=query, timeout=15)
    response.raise_for_status()
    return [hit["_source"] for hit in response.json()["hits"]["hits"]]
