"""Module 12 Integration Tests: Per-user SQLite DB, Civic Credit scoring, officer sync, and /my-complaints page."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def test_user_db_creation_and_civic_credit(tmp_path: Path, monkeypatch):
    """
    1. Per-user SQLite DB is created at data/users/user_<id>.db on first ticket.
    2. /api/auth/citizen/me returns citizen, my_tickets, and civic_credit.
    3. Civic Credit points, badge_tier, stage_counts are computed correctly.
    4. /my-complaints page serves HTTP 200.
    """
    db_file = tmp_path / "m12.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # --- Citizen registration & login ---
        r_otp = client.post(
            "/api/auth/citizen/send-otp",
            json={"phone": "+919800000012", "district": "Coimbatore"},
        )
        assert r_otp.status_code == 200
        otp = r_otp.json()["demo_otp"]

        r_ver = client.post(
            "/api/auth/citizen/verify-otp",
            json={"phone": "+919800000012", "code": otp, "district": "Coimbatore", "full_name": "Test User M12"},
        )
        assert r_ver.status_code == 200
        c_token = r_ver.json()["session_token"]
        citizen_id = r_ver.json()["citizen"]["id"]

        # Before any tickets: /api/auth/citizen/me returns empty my_tickets and Bronze with 0 points
        r_me0 = client.get("/api/auth/citizen/me", headers={"X-Citizen-Token": c_token})
        assert r_me0.status_code == 200
        me0 = r_me0.json()
        assert "my_tickets" in me0
        assert "civic_credit" in me0
        assert me0["civic_credit"]["total_points"] == 0
        assert me0["civic_credit"]["badge_tier"] == "Bronze"
        assert me0["civic_credit"]["total_tickets"] == 0

        # --- Raise 1st ticket tied to citizen ---
        r_t1 = client.post(
            "/api/text/interact",
            headers={"X-Citizen-Token": c_token},
            json={"text": "Ward 7 street light broken near post office", "language": "en"},
        )
        assert r_t1.status_code == 200
        tid1 = r_t1.json()["tracking_id"]
        assert tid1.startswith("JV-2026-")

        # Per-user DB file must exist under <data_dir>/users/user_<id>.db
        user_db_path = tmp_path / "users" / f"user_{citizen_id}.db"
        assert user_db_path.exists(), f"Per-user DB not created at {user_db_path}"

        # /api/auth/citizen/me now shows the ticket in my_tickets
        r_me1 = client.get("/api/auth/citizen/me", headers={"X-Citizen-Token": c_token})
        assert r_me1.status_code == 200
        me1 = r_me1.json()
        tids_in_me1 = [t["tracking_id"] for t in me1["my_tickets"]]
        assert tid1 in tids_in_me1

        # Points: 1 ticket × 10 = 10, no resolved yet, no KYC bonus
        cc1 = me1["civic_credit"]
        assert cc1["total_tickets"] == 1
        assert cc1["total_points"] == 10
        assert cc1["badge_tier"] == "Bronze"
        assert cc1["kyc_bonus"] == 0
        assert cc1["stage_counts"]["SUBMITTED"] >= 1
        assert cc1["citizen_id"] == citizen_id

        # /my-complaints page serves 200
        r_page = client.get("/my-complaints")
        assert r_page.status_code == 200


def test_officer_in_progress_syncs_to_user_db(tmp_path: Path, monkeypatch):
    """
    Officer PATCH -> IN_PROGRESS syncs status to per-user SQLite DB.
    /api/auth/citizen/me reflects updated status.
    """
    db_file = tmp_path / "m12b.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # Citizen
        r_otp = client.post(
            "/api/auth/citizen/send-otp",
            json={"phone": "+919800000013", "district": "Coimbatore"},
        )
        otp = r_otp.json()["demo_otp"]
        r_ver = client.post(
            "/api/auth/citizen/verify-otp",
            json={"phone": "+919800000013", "code": otp, "district": "Coimbatore"},
        )
        c_token = r_ver.json()["session_token"]
        citizen_id = r_ver.json()["citizen"]["id"]

        # Raise ticket
        r_t = client.post(
            "/api/text/interact",
            headers={"X-Citizen-Token": c_token},
            json={"text": "Ward 3 open drain flooding near school", "language": "en"},
        )
        assert r_t.status_code == 200
        tid = r_t.json()["tracking_id"]

        # Officer login (Coimbatore officer sees the ticket)
        r_off = client.post("/api/auth/officer/login", json={"officer_id": "coimbatore_off", "password": "demo123"})
        assert r_off.status_code == 200
        off_tok = r_off.json()["officer_token"]

        # Officer moves ticket to IN_PROGRESS
        r_patch = client.patch(
            f"/api/officer/tickets/{tid}",
            headers={"X-Officer-Token": off_tok},
            json={"status": "IN_PROGRESS", "assigned_officer": "Officer Ravi", "officer_notes": "Field team deployed"},
        )
        assert r_patch.status_code == 200
        assert r_patch.json()["ticket"]["status"] == "IN_PROGRESS"
        assert r_patch.json()["anti_paper_closure_lock_applied"] is False

        # Citizen's /me reflects IN_PROGRESS in my_tickets
        r_me = client.get("/api/auth/citizen/me", headers={"X-Citizen-Token": c_token})
        assert r_me.status_code == 200
        my_ticket = next((t for t in r_me.json()["my_tickets"] if t["tracking_id"] == tid), None)
        assert my_ticket is not None, "Ticket missing from citizen my_tickets after IN_PROGRESS sync"
        assert my_ticket["status"] == "IN_PROGRESS"
        assert my_ticket["assigned_officer"] == "Officer Ravi"

        # stage_counts reflects IN_PROGRESS
        stage_counts = r_me.json()["civic_credit"]["stage_counts"]
        assert stage_counts["IN_PROGRESS"] >= 1

    get_settings.cache_clear()


def test_officer_resolved_becomes_pending_verify_and_syncs(tmp_path: Path, monkeypatch):
    """
    Officer PATCH -> RESOLVED triggers ANTI-PAPER-CLOSURE LOCK:
    - Ticket status becomes PENDING_VERIFY (not RESOLVED) in central DB.
    - Per-user DB is synced with PENDING_VERIFY.
    - Citizen confirm -> RESOLVED; per-user DB syncs RESOLVED.
    - Civic Credit includes +25 bonus for RESOLVED ticket.
    """
    db_file = tmp_path / "m12c.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # Citizen
        r_otp = client.post(
            "/api/auth/citizen/send-otp",
            json={"phone": "+919800000014", "district": "Coimbatore"},
        )
        otp = r_otp.json()["demo_otp"]
        r_ver = client.post(
            "/api/auth/citizen/verify-otp",
            json={"phone": "+919800000014", "code": otp, "district": "Coimbatore"},
        )
        c_token = r_ver.json()["session_token"]
        citizen_id = r_ver.json()["citizen"]["id"]

        # Raise ticket
        r_t = client.post(
            "/api/text/interact",
            headers={"X-Citizen-Token": c_token},
            json={"text": "Ward 11 pothole on main road causing accidents", "language": "en"},
        )
        assert r_t.status_code == 200
        tid = r_t.json()["tracking_id"]

        # Officer login & patch to RESOLVED (should lock to PENDING_VERIFY)
        r_off = client.post("/api/auth/officer/login", json={"officer_id": "coimbatore_off", "password": "demo123"})
        off_tok = r_off.json()["officer_token"]

        r_patch = client.patch(
            f"/api/officer/tickets/{tid}",
            headers={"X-Officer-Token": off_tok},
            json={"status": "RESOLVED", "assigned_officer": "Officer Priya", "officer_notes": "Pothole filled"},
        )
        assert r_patch.status_code == 200
        assert r_patch.json()["ticket"]["status"] == "PENDING_VERIFY", (
            "Anti-paper-closure lock must move RESOLVED -> PENDING_VERIFY"
        )
        assert r_patch.json()["anti_paper_closure_lock_applied"] is True

        # Citizen /me sees PENDING_VERIFY synced into their user DB
        r_me1 = client.get("/api/auth/citizen/me", headers={"X-Citizen-Token": c_token})
        assert r_me1.status_code == 200
        pv_ticket = next((t for t in r_me1.json()["my_tickets"] if t["tracking_id"] == tid), None)
        assert pv_ticket is not None
        assert pv_ticket["status"] == "PENDING_VERIFY"
        assert r_me1.json()["civic_credit"]["stage_counts"]["PENDING_VERIFY"] >= 1

        # Citizen confirms resolution -> RESOLVED
        r_confirm = client.post(
            f"/api/tickets/{tid}/verify",
            json={"confirmed": True},
        )
        assert r_confirm.status_code == 200
        assert r_confirm.json()["ticket"]["status"] == "RESOLVED"

        # Citizen /me now sees RESOLVED in their DB + 35 points (10 ticket + 25 resolved)
        r_me2 = client.get("/api/auth/citizen/me", headers={"X-Citizen-Token": c_token})
        assert r_me2.status_code == 200
        resolved_ticket = next((t for t in r_me2.json()["my_tickets"] if t["tracking_id"] == tid), None)
        assert resolved_ticket is not None
        assert resolved_ticket["status"] == "RESOLVED"

        cc2 = r_me2.json()["civic_credit"]
        assert cc2["stage_counts"]["RESOLVED"] >= 1
        # 1 ticket × 10 + 1 RESOLVED × 25 = 35, no KYC bonus
        assert cc2["total_points"] == 35
        assert cc2["badge_tier"] == "Bronze"

    get_settings.cache_clear()


def test_civic_credit_kyc_bonus_and_tier_upgrade(tmp_path: Path, monkeypatch):
    """
    KYC-verified citizen gets +50 bonus. Tier upgrades tested directly against
    user_db service layer (bypassing AI pipeline to avoid async event-loop
    residue from earlier external-HTTP test modules):
    - Bronze: < 75 points
    - Silver: >= 75 points
    - Gold: >= 150 points
    Points: +10/ticket, +25/RESOLVED, +50 if kyc_verified.
    """
    import asyncio
    from app.services.user_db import upsert_user_ticket, get_user_credit_summary, get_user_db_path

    db_file = tmp_path / "m12d.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    citizen_id = 42  # synthetic citizen id; no DB needed for pure credit math

    from datetime import datetime, timezone

    def make_ticket(tracking_id: str, status: str) -> dict:
        now = datetime.now(timezone.utc).isoformat()
        return {
            "tracking_id": tracking_id,
            "district": "Coimbatore",
            "department": "Water Board",
            "category": "Water Supply",
            "ward": "Ward 1",
            "landmark": "Near Bus Stand",
            "urgency": "MEDIUM",
            "status": status,
            "english_translation": "Water pipe leak",
            "cleaned_transcript": "water pipe leak",
            "assigned_officer": None,
            "officer_notes": None,
            "reopen_count": 0,
            "sla_deadline": now,
            "created_at": now,
            "updated_at": now,
        }

    async def run_test():
        # --- 0 tickets, no KYC → 0 pts, Bronze ---
        cc0 = await get_user_credit_summary(citizen_id, kyc_verified=False)
        assert cc0["total_points"] == 0
        assert cc0["badge_tier"] == "Bronze"
        assert cc0["kyc_bonus"] == 0

        # --- 0 tickets + KYC → 50 pts, Bronze (<75) ---
        cc_kyc0 = await get_user_credit_summary(citizen_id, kyc_verified=True)
        assert cc_kyc0["total_points"] == 50
        assert cc_kyc0["kyc_bonus"] == 50
        assert cc_kyc0["badge_tier"] == "Bronze"

        # --- Seed 3 tickets (SUBMITTED) → 50 + 3×10 = 80 pts → Silver ---
        for i in range(3):
            await upsert_user_ticket(citizen_id, make_ticket(f"JV-2026-900{i}", "SUBMITTED"))

        cc1 = await get_user_credit_summary(citizen_id, kyc_verified=True)
        assert cc1["total_tickets"] == 3
        assert cc1["total_points"] == 80  # 50 KYC + 3×10
        assert cc1["badge_tier"] == "Silver"
        assert cc1["stage_counts"]["SUBMITTED"] == 3

        # --- Seed 7 more tickets → 50 + 10×10 = 150 pts → Gold ---
        for i in range(3, 10):
            await upsert_user_ticket(citizen_id, make_ticket(f"JV-2026-900{i}", "SUBMITTED"))

        cc2 = await get_user_credit_summary(citizen_id, kyc_verified=True)
        assert cc2["total_tickets"] == 10
        assert cc2["total_points"] == 150  # 50 KYC + 10×10
        assert cc2["badge_tier"] == "Gold"

        # --- 1 RESOLVED ticket adds +25 → 150 + 25 = 175 pts ---
        await upsert_user_ticket(citizen_id, make_ticket("JV-2026-9010", "RESOLVED"))
        cc3 = await get_user_credit_summary(citizen_id, kyc_verified=True)
        assert cc3["total_tickets"] == 11
        assert cc3["total_points"] == 185  # 50 KYC + 11×10 + 1×25 resolved bonus = 185
        assert cc3["badge_tier"] == "Gold"
        assert cc3["stage_counts"]["RESOLVED"] == 1

        # Confirm user DB file was created
        assert get_user_db_path(citizen_id).exists()

    asyncio.run(run_test())
    get_settings.cache_clear()


def test_my_complaints_page_serves_200(tmp_path: Path, monkeypatch):
    """/my-complaints HTTP GET returns 200 and contains the page content."""
    db_file = tmp_path / "m12e.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        r = client.get("/my-complaints")
        assert r.status_code == 200
        # Either serves the real my_complaints.html or the fallback string
        assert "My Complaints" in r.text or "my-complaints" in r.text.lower()

    get_settings.cache_clear()
