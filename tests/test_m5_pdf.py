"""Module 5 Integration Tests: Bilingual Official PDF/RTI Generator & Ticket Lookup."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.models import TicketOut
from app.services.pdf_service import generate_grievance_pdf


def test_ticket_lookup_and_bilingual_pdf_export(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "m5.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # Lookup seeded ticket
        r1 = client.get("/api/tickets/JV-2026-4021")
        assert r1.status_code == 200
        assert r1.json()["ward"] == "Ward 14"

        # Download formal petition PDF
        r2 = client.get("/api/tickets/JV-2026-4021/pdf")
        assert r2.status_code == 200
        assert r2.headers["content-type"] == "application/pdf"
        assert r2.content.startswith(b"%PDF-")
        assert len(r2.content) > 1000

        # Download NPCI correction PDF
        r3 = client.get("/api/tickets/npci-correction/pdf")
        assert r3.status_code == 200
        assert r3.content.startswith(b"%PDF-")

    get_settings.cache_clear()


def test_indic_unicode_shaping_pdf_generation():
    ticket = TicketOut(
        id=99,
        tracking_id="JV-2026-9999",
        original_transcript="वार्ड 14 में पानी की पाइप लाइन टूट गई है",
        cleaned_transcript="वार्ड 14 में पानी की पाइप लाइन टूट गई है",
        english_translation="Water pipeline broken in Ward 14",
        detected_language="hi",
        department="Water Board",
        category="Pipeline Burst",
        ward="Ward 14",
        landmark="Gandhi Nagar",
        urgency="CRITICAL",
        status="SUBMITTED",
        cluster_key="ward_14::water_board",
        cluster_count=1,
        sla_deadline="2026-11-29T12:00:00+00:00",
        created_at="2026-11-28T12:00:00+00:00",
        updated_at="2026-11-28T12:00:00+00:00",
    )
    pdf_bytes = generate_grievance_pdf(ticket)
    assert pdf_bytes.startswith(b"%PDF-")
