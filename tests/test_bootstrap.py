"""Smoke tests: app creation, healthz, metrics, studio_core tables."""

from __future__ import annotations


def test_app_creates(app):
    assert app is not None


def test_healthz(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"


def test_metrics(client):
    resp = client.get("/metrics")
    assert resp.status_code in (200, 404)  # 404 if prometheus_client not installed


def test_default_org_fixture(default_org):
    assert isinstance(default_org, int)
    assert default_org > 0


def test_todos_namespace_mounted(client):
    resp = client.get("/todos/", headers={"X-Organization": "default"})
    assert resp.status_code in (200, 400)
