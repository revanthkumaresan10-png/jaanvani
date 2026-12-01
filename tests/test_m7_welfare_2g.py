"""Module 7 Integration Tests: Proactive Schemes, eKYC Medic & 2G Missed-Call Bridge."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def test_schemes_match_and_proactive_life_event(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "m7_schemes.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        r_all = client.get("/api/schemes")
        assert r_all.status_code == 200
        assert len(r_all.json()) == 12

        r_match = client.post(
            "/api/schemes/match",
            json={"age": 62, "occupation": "farmer", "state": "TN", "bpl": True},
        )
        assert r_match.status_code == 200
        names = [s["name"] for s in r_match.json()["matched_schemes"]]
        assert any("PM-KISAN" in n for n in names)

        r_life = client.post(
            "/api/schemes/life-event",
            json={"household_id": 1, "event_type": "turned_60"},
        )
        assert r_life.status_code == 200
        unlocked_names = [s["name"] for s in r_life.json()["unlocked_schemes"]]
        assert any("Old Age Pension" in n for n in unlocked_names)

        # Voice eKYC Medic diagnostic
        r_ekyc = client.post(
            "/api/text/interact",
            json={"text": "Mera MGNREGA paisa band ho gaya, eKYC aur fingerprint match nahi ho raha"},
        )
        assert r_ekyc.status_code == 200
        assert r_ekyc.json()["intent"] == "ekyc_medic"
        assert "NPCI" in r_ekyc.json()["reply_text"]

    get_settings.cache_clear()


def test_2g_missed_call_bridge_simulator(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "m7_2g.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        resp = client.post(
            "/api/telephony/missed-call",
            json={
                "phone_number": "+919876543210",
                "spoken_query": "Ward 14 mein Gandhi Nagar ke paas paani ki pipe toot gayi hai",
                "language": "hi",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["callback_initiated"] is True
        assert data["phone_masked"] == "******3210"
        assert "JV-2026-" in data["sms_preview"]
        assert data["interaction"]["tracking_id"].startswith("JV-2026-")

    get_settings.cache_clear()
