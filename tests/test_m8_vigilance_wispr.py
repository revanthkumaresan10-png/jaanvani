"""Module 8 Integration Tests: Anti-Bribe Vigilance & Wispr Flow MCP Sync."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app
from app.services.wispr_adapter import get_wispr_rest_status


def test_vigilance_bribe_report_and_wispr_mcp_sync(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "m8.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    assert "key not set" in get_wispr_rest_status(Settings(_env_file=None, wispr_api_key=""))

    with TestClient(app) as client:
        # 1. Anonymous bribe report
        r1 = client.post(
            "/api/vigilance/bribe-report",
            json={
                "ward": "Ward 14",
                "office_type": "Water Board Desk",
                "officer_role": "Middleman",
                "demanded_amount": 300,
                "service_type": "Pipe Repair",
            },
        )
        assert r1.status_code == 200
        assert r1.json()["ephemeral"] is True
        assert r1.json()["status"] == "logged_anonymously"

        r2 = client.get("/api/vigilance/summary")
        assert r2.status_code == 200
        assert any(h["ward"] == "Ward 14" and h["report_count"] >= 2 for h in r2.json()["hotspots"])

        # 2. Wispr MCP field briefing sync links to Ward 14 open tickets
        r3 = client.post(
            "/api/officer/wispr-sync",
            json={
                "officer_id": "OFF-WARD14",
                "ward": "Ward 14",
                "title": "Ward 14 Valve Inspection (Wispr Scratchpad)",
                "summary": "Main distribution valve near Gandhi Nagar School needs 6-inch coupling replacement.",
                "source": "wispr_mcp",
            },
        )
        assert r3.status_code == 200
        briefing = r3.json()
        assert len(briefing["linked_ticket_ids"]) >= 3
        assert "JV-2026-4021" in briefing["linked_ticket_ids"]

        r4 = client.get("/api/officer/briefings")
        assert r4.status_code == 200
        assert len(r4.json()["briefings"]) >= 1

    get_settings.cache_clear()
