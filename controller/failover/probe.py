"""Synthetic probe against a real CMS page (not a shallow /healthz)."""
from dataclasses import dataclass

import requests


@dataclass(frozen=True)
class ProbeResult:
    healthy: bool
    status: int | None
    detail: str


def classify_status(status):
    """5xx means the CMS cannot serve customers; 2xx-4xx means it can."""
    return status < 500


def probe(url, timeout, session=requests):
    try:
        response = session.get(url, timeout=timeout, allow_redirects=False)
    except requests.RequestException as exc:
        return ProbeResult(healthy=False, status=None, detail=type(exc).__name__)
    return ProbeResult(
        healthy=classify_status(response.status_code),
        status=response.status_code,
        detail=response.reason or "",
    )
