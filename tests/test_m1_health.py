"""Module 1 Integration Tests: Core Config, Zero-Key Startup & Health."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app

client = TestClient(app)


def test_health_endpoint_ok():
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["app"] == "JanVaani"
    assert "providers" in payload
    assert "browser_fallback" in payload["providers"]


def test_zero_key_reports_key_not_set():
    settings = Settings(
        _env_file=None,
        gemini_api_key="",
        sarvam_api_key="",
        groq_api_key="",
        wispr_api_key="",
    )
    assert settings.zero_key_mode is True
    statuses = settings.provider_status()
    assert statuses["gemini"] == "key not set"
    assert statuses["sarvam"] == "key not set"
    assert statuses["groq"] == "key not set"
    assert statuses["wispr_api"] == "key not set"


def test_root_page_loads_without_keys():
    response = client.get("/")
    assert response.status_code == 200
    assert "JanVaani" in response.text
