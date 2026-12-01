"""Module 4 Integration Tests: Civic Brain, Self-Correction, Slot-Filling & EXIF Scrub."""

import io
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.database import init_db
from app.main import app
from app.services.civic_brain import resolve_self_corrections, scrub_image_exif


def test_self_correction_diff_resolution():
    cleaned, diffs = resolve_self_corrections(
        "Arre bhaiya Ward 12, nahi sorry Ward 14 mein umm paani nahi aa raha"
    )
    assert "Ward 14" in cleaned
    assert "Ward 12" not in cleaned
    assert len(diffs) >= 1
    assert diffs[0].original == "Ward 12"
    assert diffs[0].corrected == "Ward 14"


def test_multiturn_slot_fill_and_ticket_creation(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "m4.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # Turn 1: missing landmark
        r1 = client.post(
            "/api/text/interact",
            json={
                "text": "Ward 12, nahi sorry Ward 14 mein 4 din se paani nahi aa raha",
                "session_id": "sess_test_m4",
                "source": "wispr_flow",
            },
        )
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["intent"] == "grievance"
        assert d1["slots"]["ward"] == "Ward 14"
        assert d1["slots"]["department"] == "Water Board"
        assert d1["slots"]["urgency"] == "CRITICAL"
        assert "landmark" in d1["missing_slots"]
        assert d1["tracking_id"] is None

        # Turn 2: supply missing landmark -> creates ticket + increments cluster
        r2 = client.post(
            "/api/text/interact",
            json={
                "text": "Gandhi Nagar school ke paas",
                "session_id": "sess_test_m4",
                "source": "wispr_flow",
            },
        )
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["missing_slots"] == []
        assert d2["tracking_id"].startswith("JV-2026-")
        assert "Rs 0" in d2["statutory_fee_text"]
        assert d2["ticket"]["cluster_count"] >= 2

        # Status check on seeded ticket
        r3 = client.post(
            "/api/text/interact",
            json={"text": "Meri complaint JV-2026-4021 ka status kya hai"},
        )
        assert r3.status_code == 200
        d3 = r3.json()
        assert d3["intent"] == "status_check"
        assert d3["tracking_id"] == "JV-2026-4021"

    get_settings.cache_clear()


def test_voice_interact_multipart_and_exif_scrubbing(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "m4_voice.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    # Create synthetic JPEG with EXIF data
    img = Image.new("RGB", (64, 64), color=(200, 50, 50))
    exif = img.getexif()
    exif[0x010F] = "FakePhoneGPS"
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    saved_path = scrub_image_exif(buf.getvalue(), upload_dir=tmp_path)
    assert saved_path is not None
    with Image.open(saved_path) as clean_img:
        assert len(clean_img.getexif()) == 0

    with TestClient(app) as client:
        resp = client.post(
            "/api/voice/interact",
            data={
                "fallback_transcript": "Ward 7 transformer mein sparks aa rahe hain near Bus Stand",
                "language": "hi",
            },
            files={"photo": ("hazard.jpg", buf.getvalue(), "image/jpeg")},
        )
        assert resp.status_code == 200
        payload = resp.json()
        assert payload["slots"]["urgency"] == "CRITICAL" or payload["ticket"]["urgency"] == "CRITICAL"
        assert payload["tracking_id"].startswith("JV-2026-")

    get_settings.cache_clear()


def test_guided_4step_problem_evidence_address_ticket_flow(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "m4_guided.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    img = Image.new("RGB", (40, 40), color=(10, 120, 200))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")

    with TestClient(app) as client:
        # Step 1: Problem -> identifies sector & asks when it occurred
        r1 = client.post(
            "/api/text/interact",
            json={"text": "Street light not working", "session_id": "guided_1", "language": "en", "guided_flow": True},
        )
        assert r1.status_code == 200
        assert r1.json()["slots"]["department"] == "Electricity Board"
        assert "when_occurred" in r1.json()["missing_slots"]

        # Step 2: When it occurred -> asks for address/ward
        r1b = client.post(
            "/api/text/interact",
            json={"text": "Since yesterday night", "session_id": "guided_1", "language": "en", "guided_flow": True},
        )
        assert r1b.status_code == 200
        assert "ward" in r1b.json()["missing_slots"]

        # Step 3: Provide Ward & Landmark -> asks for proof (photo/video/file)
        r2 = client.post(
            "/api/text/interact",
            json={"text": "Ward 14 near Bus Stand", "session_id": "guided_1", "language": "en", "guided_flow": True},
        )
        assert r2.status_code == 200
        assert "evidence" in r2.json()["missing_slots"]

        # Step 4: Upload photo proof -> scans/analyzes & creates ticket
        r3 = client.post(
            "/api/voice/interact",
            data={"session_id": "guided_1", "language": "en", "fallback_transcript": "Uploaded photo evidence", "guided_flow": "true"},
            files={"photo": ("pole.jpg", buf.getvalue(), "image/jpeg")},
        )
        assert r3.status_code == 200
        assert r3.json()["tracking_id"].startswith("JV-2026-")

    get_settings.cache_clear()
