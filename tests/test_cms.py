import pytest

from cms.app import create_app
from cms.config import load_settings
from cms.faults import FaultInjector

BASE_ENV = {"CMS_DATABASE_URL": "postgres://x", "CMS_SITE_NAME": "Shop"}


@pytest.fixture
def client():
    return create_app(load_settings(BASE_ENV)).test_client()


def test_pages_render_when_healthy(client):
    assert client.get("/").status_code == 200
    assert client.get("/products/aurora-sneaker").status_code == 200
    assert client.get("/products/unknown").status_code == 404


def test_manual_fault_breaks_pages_but_not_healthz(client):
    client.post("/admin/fault", json={"reason": "db down"})
    response = client.get("/")
    assert response.status_code == 500
    assert b"db down" in response.data
    assert client.get("/healthz").status_code == 200
    client.delete("/admin/fault")
    assert client.get("/").status_code == 200


def test_missing_core_setting_returns_500():
    app = create_app(load_settings({"CMS_SITE_NAME": "Shop"}))
    response = app.test_client().get("/")
    assert response.status_code == 500
    assert b"CMS_DATABASE_URL" in response.data


def test_random_mode_uses_rate():
    assert FaultInjector(mode="random", rate=0.5, rng=lambda: 0.1).failure_reason()
    assert FaultInjector(mode="random", rate=0.5, rng=lambda: 0.9).failure_reason() is None


def test_scheduled_mode_cycles():
    now = [0.0]
    faults = FaultInjector(mode="scheduled", healthy_seconds=10, failing_seconds=5,
                           clock=lambda: now[0])
    now[0] = 9
    assert faults.failure_reason() is None
    now[0] = 12
    assert faults.failure_reason()
    now[0] = 16
    assert faults.failure_reason() is None


def test_unknown_mode_rejected():
    with pytest.raises(ValueError):
        FaultInjector(mode="chaos")
