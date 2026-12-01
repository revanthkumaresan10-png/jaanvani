"""Module 6 Integration Tests: Officer Triage, Ward Clustering & Anti-Paper-Closure Lock."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def test_officer_clusters_and_anti_paper_closure_lock(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "m6.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # 1. Officer dashboard lists seeded tickets, KPIs, and Ward 14 cluster
        r1 = client.get("/api/officer/tickets")
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["kpis"]["total"] >= 6
        assert any(c["ward"] == "Ward 14" and c["report_count"] >= 3 for c in d1["clusters"])

        # 2. Officer tries to mark JV-2026-4021 RESOLVED -> locked to PENDING_VERIFY
        r2 = client.patch(
            "/api/officer/tickets/JV-2026-4021",
            json={"status": "RESOLVED", "officer_notes": "Replaced valve"},
        )
        assert r2.status_code == 200
        assert r2.json()["anti_paper_closure_lock_applied"] is True
        assert r2.json()["ticket"]["status"] == "PENDING_VERIFY"

        # 3. Citizen disputes 3 times -> 2 reopens, 3rd escalates to ESCALATED_NODAL
        for expected_status in ("REOPENED_DISPUTE", "REOPENED_DISPUTE", "ESCALATED_NODAL"):
            rv = client.post(
                "/api/tickets/JV-2026-4021/verify",
                json={"confirmed": False, "feedback_text": "Still no water"},
            )
            assert rv.status_code == 200
            assert rv.json()["ticket"]["status"] == expected_status

        # 4. Citizen confirms JV-2026-4024 (PENDING_VERIFY) -> locks RESOLVED
        rc = client.post(
            "/api/tickets/JV-2026-4024/verify",
            json={"confirmed": True},
        )
        assert rc.status_code == 200
        assert rc.json()["ticket"]["status"] == "RESOLVED"

    get_settings.cache_clear()


def test_ward_neighbor_anti_collusion_vouch(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "m6_vouch.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # Move JV-2026-4021 to PENDING_VERIFY
        client.patch("/api/officer/tickets/JV-2026-4021", json={"status": "RESOLVED"})

        # First neighbor vouch
        v1 = client.post(
            "/api/tickets/JV-2026-4021/ward-vouch",
            json={"household_phone": "9900000001", "ward": "Ward 14", "still_broken": True},
        )
        assert v1.status_code == 200
        assert v1.json()["broken_vouches"] == 1

        # Duplicate household rejected (anti-collusion)
        v_dup = client.post(
            "/api/tickets/JV-2026-4021/ward-vouch",
            json={"household_phone": "9900000001", "ward": "Ward 14", "still_broken": True},
        )
        assert v_dup.status_code == 409

        # 2nd and 3rd distinct neighbors -> auto-reopens ticket
        client.post(
            "/api/tickets/JV-2026-4021/ward-vouch",
            json={"household_phone": "9900000002", "ward": "Ward 14", "still_broken": True},
        )
        v3 = client.post(
            "/api/tickets/JV-2026-4021/ward-vouch",
            json={"household_phone": "9900000003", "ward": "Ward 14", "still_broken": True},
        )
        assert v3.status_code == 200
        assert v3.json()["broken_vouches"] == 3
        assert v3.json()["ticket"]["status"] == "REOPENED_DISPUTE"

    get_settings.cache_clear()
