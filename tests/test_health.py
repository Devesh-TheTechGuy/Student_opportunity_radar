"""Tests for the /health endpoint."""

from fastapi.testclient import TestClient

from app import __version__
from app.config import get_settings
from app.main import app, create_app

client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == __version__
    assert "environment" in body


def test_health_does_not_leak_secrets() -> None:
    response = client.get("/health")
    text = response.text.lower()
    assert "secret" not in text
    assert "database" not in text
    assert "api_key" not in text


def test_development_exposes_api_docs() -> None:
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_production_disables_api_docs_and_openapi(monkeypatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("APP_SECRET_KEY", "test-only-non-default-secret")
    get_settings.cache_clear()
    production_client = TestClient(create_app())

    assert production_client.get("/docs").status_code == 404
    assert production_client.get("/redoc").status_code == 404
    assert production_client.get("/openapi.json").status_code == 404
    assert production_client.get("/health").status_code == 200
