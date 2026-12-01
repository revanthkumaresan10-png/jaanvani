"""Module 10 Integration Tests: Full End-to-End Closed-Loop & Round 2 Pitch Deck."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from scripts.build_pitch_deck import SLIDES, build_deck


def test_full_end_to_end_citizen_officer_citizen_loop(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "m10_e2e.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # 1. Health check in zero-key mode
        h = client.get("/api/health")
        assert h.status_code == 200

        # 2. Citizen speaks self-correcting complaint
        t1 = client.post(
            "/api/text/interact",
            json={
                "text": "Ward 12, nahi sorry Ward 14 mein 4 din se paani nahi aa raha",
                "session_id": "e2e_sess_1",
                "source": "wispr_flow",
            },
        )
        assert t1.status_code == 200
        assert t1.json()["slots"]["ward"] == "Ward 14"
        assert "landmark" in t1.json()["missing_slots"]

        # 3. Citizen provides missing landmark -> creates ticket
        t2 = client.post(
            "/api/text/interact",
            json={"text": "Gandhi Nagar school ke paas", "session_id": "e2e_sess_1"},
        )
        assert t2.status_code == 200
        tid = t2.json()["tracking_id"]
        assert tid.startswith("JV-2026-")

        # 4. Citizen downloads formal bilingual PDF
        pdf_resp = client.get(f"/api/tickets/{tid}/pdf")
        assert pdf_resp.status_code == 200
        assert pdf_resp.headers["content-type"] == "application/pdf"
        assert pdf_resp.content.startswith(b"%PDF-")

        # 5. Officer marks resolved -> Anti-Paper-Closure Lock enforces PENDING_VERIFY
        off_upd = client.patch(f"/api/officer/tickets/{tid}", json={"status": "RESOLVED"})
        assert off_upd.status_code == 200
        assert off_upd.json()["ticket"]["status"] == "PENDING_VERIFY"

        # 6. Citizen disputes once -> REOPENED_DISPUTE
        disp = client.post(f"/api/tickets/{tid}/verify", json={"confirmed": False, "feedback_text": "Still dry"})
        assert disp.status_code == 200
        assert disp.json()["ticket"]["status"] == "REOPENED_DISPUTE"

        # 7. Officer fixes & marks resolved -> PENDING_VERIFY -> Citizen confirms -> RESOLVED
        client.patch(f"/api/officer/tickets/{tid}", json={"status": "RESOLVED"})
        conf = client.post(f"/api/tickets/{tid}/verify", json={"confirmed": True})
        assert conf.status_code == 200
        assert conf.json()["ticket"]["status"] == "RESOLVED"

    get_settings.cache_clear()


def test_pitch_deck_pdf_meets_round2_rules(tmp_path: Path):
    out_pdf = tmp_path / "pitch_deck.pdf"
    build_deck(out_pdf)
    assert out_pdf.exists()
    size_bytes = out_pdf.stat().st_size
    assert size_bytes > 2000
    assert size_bytes <= 10 * 1024 * 1024  # <= 10 MB
    assert len(SLIDES) <= 30
    assert out_pdf.read_bytes().startswith(b"%PDF-")
