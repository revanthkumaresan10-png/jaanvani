"""Module 9 Integration Tests: Citizen Voice Portal & Officer Dashboard UI."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def test_ui_html_and_static_assets_serve_cleanly(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "m9.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        r_html = client.get("/")
        assert r_html.status_code == 200
        assert "JanVaani" in r_html.text
        assert "Which language do you prefer to speak?" in r_html.text
        assert "Tap to Speak" in r_html.text
        assert "Wispr Flow Hands-Free Dictation Bar" in r_html.text
        assert "Citizen Voice Portal" in r_html.text

        r_greet = client.get("/api/voice/greet?language=ta")
        assert r_greet.status_code == 200
        assert r_greet.json()["language"] == "ta"
        assert "JanVaani" in r_greet.json()["greeting_text"]

        r_js = client.get("/static/app.js")
        assert r_js.status_code == 200
        assert "toggleRecording" in r_js.text

        r_css = client.get("/static/styles.css")
        assert r_css.status_code == 200
        assert "mic-recording" in r_css.text

    get_settings.cache_clear()
