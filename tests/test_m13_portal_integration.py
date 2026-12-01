"""Module 13 Integration Tests: JanVaani R1, R2, R3 Portal Integration."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def test_cross_portal_navigation_and_embedded_ui_features(tmp_path: Path, monkeypatch):
    """Verify R1, R2, R3 HTML/JS features and cross-portal top-nav links on /, /my-complaints, /officer."""
    db_file = tmp_path / "m13_ui.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        r_root = client.get("/")
        r_mc = client.get("/my-complaints")
        r_off = client.get("/officer")

        for resp in (r_root, r_mc, r_off):
            assert resp.status_code == 200

        # Citizen pages (/, /my-complaints) have links to / and /my-complaints
        assert 'href="/"' in r_root.text
        assert 'href="/my-complaints"' in r_root.text
        assert 'href="/"' in r_mc.text or 'Citizen Voice Portal' in r_mc.text
        assert 'href="/my-complaints"' in r_mc.text or 'My Complaints' in r_mc.text

        # Officer portal is a secure isolated admin portal — no /officer link on citizen pages
        # Officer page contains "District Officer" branding
        assert "District Officer" in r_off.text

        # Preserve existing test substrings
        assert "JanVaani" in r_root.text
        assert "Which language do you prefer to speak?" in r_root.text
        assert "Tap to Speak" in r_root.text
        assert "Wispr Flow Hands-Free Dictation Bar" in r_root.text
        # District Officer Portal link removed from citizen home page for secure isolation
        assert "My Complaints" in r_mc.text
        assert "District Officer Portal" in r_off.text

        # R1 embedded profile, civic credit, and 4-stage tracker on /
        assert "citizenProfileCard" in r_root.text
        assert "civicCreditCard" in r_root.text
        assert "creditTotalPoints" in r_root.text
        assert "creditBadgeTier" in r_root.text
        assert "myTicketsList" in r_root.text
        assert "refreshMyDashboard" in r_root.text

        r_app_js = client.get("/static/app.js")
        assert r_app_js.status_code == 200
        assert "toggleRecording" in r_app_js.text
        assert "renderCivicCredit" in r_app_js.text
        assert "renderStageBar" in r_app_js.text
        assert "citizenVerify" in r_app_js.text
        assert "X-Citizen-Token" in r_app_js.text
        assert "uploadEvidenceOnly" in r_app_js.text

        r_mc_js = client.get("/static/my_complaints.js")
        assert r_mc_js.status_code == 200
        assert "verifyComplaint" in r_mc_js.text
        assert "/api/auth/citizen/me" in r_mc_js.text

        # R2 filter bar & citizen attribution hooks on /officer
        assert "officerStatusFilter" in r_off.text
        assert "officerStatusPills" in r_off.text
        assert "officerDistrictFilter" in r_off.text
        assert "officerSearchInput" in r_off.text
        assert "officerRaiseTab" in r_off.text
        assert "officerHistoryTab" in r_off.text
        assert "tokenHistoryModal" in r_off.text

        r_off_js = client.get("/static/officer.js")
        assert r_off_js.status_code == 200
        assert "buildCitizenAttributionHtml" in r_off_js.text
        assert "citizen_user_id" in r_off_js.text
        assert "citizen_kyc_verified" in r_off_js.text
        assert "Assign &amp; Start Work" in r_off_js.text
        assert "Mark Done" in r_off_js.text
        assert "submitOfficerToken" in r_off_js.text
        assert "loadTokenHistory" in r_off_js.text
        assert "showTokenHistoryModal" in r_off_js.text

    get_settings.cache_clear()


def test_citizen_confirm_dispute_sync_and_civic_credit(tmp_path: Path, monkeypatch):
    """
    Confirming or disputing a finished ticket updates persisted ticket state and
    civic credit identically across /api/auth/citizen/me (backing both / and /my-complaints),
    and ward-neighbor vouching syncs to per-user DB.
    """
    db_file = tmp_path / "m13_citizen_sync.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        r_reg = client.post(
            "/api/auth/citizen/register",
            json={
                "user_id": "kavya01",
                "password": "pass1234",
                "phone": "+919876540001",
                "full_name": "Kavya Devi",
                "district": "Coimbatore",
            },
        )
        assert r_reg.status_code == 200
        c_token = r_reg.json()["session_token"]

        # Raise two citizen-attributed complaints
        r_t1 = client.post(
            "/api/text/interact",
            headers={"X-Citizen-Token": c_token},
            json={"text": "Ward 14 near Market water pipe burst", "language": "en"},
        )
        assert r_t1.status_code == 200
        tid1 = r_t1.json()["tracking_id"]

        r_t2 = client.post(
            "/api/text/interact",
            headers={"X-Citizen-Token": c_token},
            json={"text": "Ward 14 near Bus Stand street light broken", "language": "en"},
        )
        assert r_t2.status_code == 200
        tid2 = r_t2.json()["tracking_id"]

        # Officer login & mark both RESOLVED -> Anti-Paper-Closure Lock sets PENDING_VERIFY
        off_tok = client.post(
            "/api/auth/officer/login",
            json={"officer_id": "coimbatore_off", "password": "demo123"},
        ).json()["officer_token"]

        for tid in (tid1, tid2):
            p = client.patch(
                f"/api/officer/tickets/{tid}",
                headers={"X-Officer-Token": off_tok},
                json={"status": "RESOLVED", "officer_notes": "Field repair completed"},
            )
            assert p.status_code == 200
            assert p.json()["ticket"]["status"] == "PENDING_VERIFY"

        # 1) Citizen confirms tid1 -> RESOLVED, civic credit = 2*10 + 1*25 = 45
        v1 = client.post(
            f"/api/tickets/{tid1}/verify",
            headers={"X-Citizen-Token": c_token},
            json={"confirmed": True, "feedback_text": "Fixed"},
        )
        assert v1.status_code == 200
        assert v1.json()["ticket"]["status"] == "RESOLVED"
        assert v1.json()["civic_credit"]["total_points"] == 45

        me1 = client.get("/api/auth/citizen/me", headers={"X-Citizen-Token": c_token}).json()
        t1_me = next(t for t in me1["my_tickets"] if t["tracking_id"] == tid1)
        assert t1_me["status"] == "RESOLVED"
        assert me1["civic_credit"]["total_points"] == 45
        assert me1["civic_credit"]["stage_counts"]["RESOLVED"] == 1
        assert me1["civic_credit"]["stage_counts"]["PENDING_VERIFY"] == 1

        # 2) Citizen disputes tid2 -> REOPENED_DISPUTE, civic credit remains 45
        v2 = client.post(
            f"/api/tickets/{tid2}/verify",
            headers={"X-Citizen-Token": c_token},
            json={"confirmed": False, "feedback_text": "Light still flickering"},
        )
        assert v2.status_code == 200
        assert v2.json()["ticket"]["status"] == "REOPENED_DISPUTE"

        me2 = client.get("/api/auth/citizen/me", headers={"X-Citizen-Token": c_token}).json()
        t2_me = next(t for t in me2["my_tickets"] if t["tracking_id"] == tid2)
        assert t2_me["status"] == "REOPENED_DISPUTE"
        assert t2_me["reopen_count"] == 1
        assert me2["civic_credit"]["total_points"] == 45
        assert me2["civic_credit"]["stage_counts"]["REOPENED_DISPUTE"] == 1

        # 3) Optional KYC adds +50 bonus -> 95 points (Silver tier)
        r_kyc = client.post(
            "/api/auth/citizen/kyc",
            headers={"X-Citizen-Token": c_token},
            json={"full_name": "Kavya Devi", "aadhaar_last4": "9876"},
        )
        assert r_kyc.status_code == 200
        me3 = client.get("/api/auth/citizen/me", headers={"X-Citizen-Token": c_token}).json()
        assert me3["civic_credit"]["kyc_bonus"] == 50
        assert me3["civic_credit"]["total_points"] == 95
        assert me3["civic_credit"]["badge_tier"] == "Silver"

        # 4) 3-neighbor ward vouch reopens tid1 and syncs to user_<id>.db
        for idx in range(1, 4):
            wv = client.post(
                f"/api/tickets/{tid1}/ward-vouch",
                json={"household_phone": f"999000100{idx}", "ward": "Ward 14", "still_broken": True},
            )
            assert wv.status_code == 200
        me4 = client.get("/api/auth/citizen/me", headers={"X-Citizen-Token": c_token}).json()
        t1_me4 = next(t for t in me4["my_tickets"] if t["tracking_id"] == tid1)
        assert t1_me4["status"] == "REOPENED_DISPUTE"

    get_settings.cache_clear()


def test_officer_and_admin_attribution_filtering_and_stage_persistence(tmp_path: Path, monkeypatch):
    """
    Verify R2:
    - GET /api/officer/tickets exposes citizen attribution (name, user_id, phone, kyc_verified).
    - Newly created (SUBMITTED) complaints are surfaced via KPIs, ordering, and ?status=NEW / SUBMITTED.
    - Stage filters work for SUBMITTED, IN_PROGRESS, PENDING_VERIFY, REOPENED, RESOLVED.
    - District scoping holds for district officers while admin sees all districts + optional ?district= filter.
    - Assign & Start Work (IN_PROGRESS) and Mark Done (PENDING_VERIFY) persist across reloads.
    """
    db_file = tmp_path / "m13_officer_admin.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # Citizen 1 (Coimbatore, KYC verified)
        c1_reg = client.post(
            "/api/auth/citizen/register",
            json={
                "user_id": "aravind01",
                "password": "secret1",
                "phone": "+919876511111",
                "full_name": "Aravind Raj",
                "district": "Coimbatore",
            },
        )
        assert c1_reg.status_code == 200
        c1_tok = c1_reg.json()["session_token"]
        client.post(
            "/api/auth/citizen/kyc",
            headers={"X-Citizen-Token": c1_tok},
            json={"full_name": "Aravind Raj", "aadhaar_last4": "4455"},
        )
        coim_tid = client.post(
            "/api/text/interact",
            headers={"X-Citizen-Token": c1_tok},
            json={"text": "Ward 9 near Temple Road drainage overflow", "language": "en"},
        ).json()["tracking_id"]

        # Citizen 2 (Chennai)
        c2_reg = client.post(
            "/api/auth/citizen/register",
            json={
                "user_id": "meena02",
                "password": "secret2",
                "phone": "+919876522222",
                "full_name": "Meena Sundaram",
                "district": "Chennai",
            },
        )
        assert c2_reg.status_code == 200
        c2_tok = c2_reg.json()["session_token"]
        chen_tid = client.post(
            "/api/text/interact",
            headers={"X-Citizen-Token": c2_tok},
            json={"text": "Ward 5 near Central Station garbage pile", "language": "en"},
        ).json()["tracking_id"]

        # Logins
        coim_login = client.post(
            "/api/auth/officer/login",
            json={"officer_id": "coimbatore_off", "password": "demo123"},
        ).json()
        coim_off_tok = coim_login["officer_token"]
        coim_off_name = coim_login["officer"]["full_name"]
        admin_tok = client.post(
            "/api/auth/officer/login",
            json={"officer_id": "admin", "password": "admin123"},
        ).json()["officer_token"]

        # 1) Coimbatore officer: scoped even if ?district=Chennai passed, sees citizen attribution
        r_coim = client.get(
            "/api/officer/tickets?district=Chennai",
            headers={"X-Officer-Token": coim_off_tok},
        )
        assert r_coim.status_code == 200
        d_coim = r_coim.json()
        assert all(t["district"] == "Coimbatore" for t in d_coim["tickets"])
        assert d_coim["kpis"]["submitted"] >= 1
        assert "in_progress" in d_coim["kpis"]

        coim_ticket = next(t for t in d_coim["tickets"] if t["tracking_id"] == coim_tid)
        assert coim_ticket["citizen_name"] == "Aravind Raj"
        assert coim_ticket["citizen_user_id"] == "aravind01"
        assert coim_ticket["citizen_phone"] == "+919876511111"
        assert coim_ticket["citizen_kyc_verified"] is True
        assert coim_ticket["citizen_district"] == "Coimbatore"

        # Cross-district PATCH forbidden for Coimbatore officer
        r_cross = client.patch(
            f"/api/officer/tickets/{chen_tid}",
            headers={"X-Officer-Token": coim_off_tok},
            json={"status": "IN_PROGRESS"},
        )
        assert r_cross.status_code == 403

        # 2) Filter NEW / SUBMITTED
        r_new = client.get("/api/officer/tickets?status=NEW", headers={"X-Officer-Token": coim_off_tok})
        assert r_new.status_code == 200
        assert any(t["tracking_id"] == coim_tid for t in r_new.json()["tickets"])
        assert all(t["status"] == "SUBMITTED" for t in r_new.json()["tickets"])

        # 3) Assign & Start Work (IN_PROGRESS) -> persists on reload & ?status=IN_PROGRESS
        r_prog = client.patch(
            f"/api/officer/tickets/{coim_tid}",
            headers={"X-Officer-Token": coim_off_tok},
            json={"status": "IN_PROGRESS"},
        )
        assert r_prog.status_code == 200
        assert r_prog.json()["ticket"]["status"] == "IN_PROGRESS"
        assert r_prog.json()["ticket"]["assigned_officer"] == coim_off_name

        r_inprog = client.get("/api/officer/tickets?status=IN_PROGRESS", headers={"X-Officer-Token": coim_off_tok})
        assert any(t["tracking_id"] == coim_tid for t in r_inprog.json()["tickets"])

        # 4) Mark Done (RESOLVED) -> Anti-Paper-Closure Lock -> PENDING_VERIFY
        r_done = client.patch(
            f"/api/officer/tickets/{coim_tid}",
            headers={"X-Officer-Token": coim_off_tok},
            json={"status": "RESOLVED"},
        )
        assert r_done.status_code == 200
        assert r_done.json()["ticket"]["status"] == "PENDING_VERIFY"

        r_pv = client.get("/api/officer/tickets?status=PENDING_VERIFY", headers={"X-Officer-Token": coim_off_tok})
        assert any(t["tracking_id"] == coim_tid for t in r_pv.json()["tickets"])

        # 5) Citizen disputes -> filterable via ?status=REOPENED
        client.post(
            f"/api/tickets/{coim_tid}/verify",
            headers={"X-Citizen-Token": c1_tok},
            json={"confirmed": False, "feedback_text": "Drain still blocked"},
        )
        r_reop = client.get("/api/officer/tickets?status=REOPENED", headers={"X-Officer-Token": coim_off_tok})
        assert any(t["tracking_id"] == coim_tid for t in r_reop.json()["tickets"])

        # 6) Officer resolves again & citizen confirms -> filterable via ?status=RESOLVED
        client.patch(
            f"/api/officer/tickets/{coim_tid}",
            headers={"X-Officer-Token": coim_off_tok},
            json={"status": "RESOLVED"},
        )
        client.post(
            f"/api/tickets/{coim_tid}/verify",
            headers={"X-Citizen-Token": c1_tok},
            json={"confirmed": True},
        )
        r_res = client.get("/api/officer/tickets?status=RESOLVED", headers={"X-Officer-Token": coim_off_tok})
        assert any(t["tracking_id"] == coim_tid for t in r_res.json()["tickets"])

        # 7) Admin sees all districts by default AND can optionally filter ?district=Chennai and ?search=meena02
        r_adm_all = client.get("/api/officer/tickets", headers={"X-Officer-Token": admin_tok})
        assert r_adm_all.status_code == 200
        all_tix = r_adm_all.json()["tickets"]
        assert len({t["district"] for t in all_tix}) >= 2
        assert any(t["tracking_id"] == coim_tid for t in all_tix)
        assert any(t["tracking_id"] == chen_tid for t in all_tix)
        # Newly submitted Chennai ticket must appear ahead of resolved Coimbatore ticket
        chen_idx = next(i for i, t in enumerate(all_tix) if t["tracking_id"] == chen_tid)
        coim_idx = next(i for i, t in enumerate(all_tix) if t["tracking_id"] == coim_tid)
        assert chen_idx < coim_idx

        r_adm_chen = client.get(
            "/api/officer/tickets?district=Chennai",
            headers={"X-Officer-Token": admin_tok},
        )
        assert r_adm_chen.status_code == 200
        chen_tix = r_adm_chen.json()["tickets"]
        assert all(t["district"] == "Chennai" for t in chen_tix)
        chen_ticket = next(t for t in chen_tix if t["tracking_id"] == chen_tid)
        assert chen_ticket["citizen_name"] == "Meena Sundaram"
        assert chen_ticket["citizen_user_id"] == "meena02"

        r_adm_search = client.get(
            "/api/officer/tickets?search=meena02",
            headers={"X-Officer-Token": admin_tok},
        )
        assert r_adm_search.status_code == 200
        assert [t["tracking_id"] for t in r_adm_search.json()["tickets"]] == [chen_tid]

    get_settings.cache_clear()


def test_officer_token_generation_and_history_desk(tmp_path: Path, monkeypatch):
    """
    Verify Admin/Officer Token Generation & Storing, plus History Audit Desk:
    - POST /api/officer/tokens generates unique tracking ID JV-2026-XXXX, sets assigned_officer,
      stores audit log entry with source=officer_desk, and links/syncs to citizen user DB if phone provided.
    - GET /api/officer/tokens/history returns history records, statistics, and supports filtering by source_type and status.
    - GET /api/officer/tokens/{tracking_id}/history returns complete chronological audit timeline.
    """
    db_file = tmp_path / "m13_token_history.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # Register a citizen with a phone
        reg_resp = client.post(
            "/api/auth/citizen/register",
            json={
                "user_id": "ganesh01",
                "password": "mypassword1",
                "phone": "+919876599999",
                "full_name": "Ganesh Moorthy",
                "district": "Coimbatore",
            },
        )
        assert reg_resp.status_code == 200
        cit_token = reg_resp.json()["session_token"]

        # Login as Coimbatore Officer
        coim_login = client.post(
            "/api/auth/officer/login",
            json={"officer_id": "coimbatore_off", "password": "demo123"},
        ).json()
        off_token = coim_login["officer_token"]
        off_name = coim_login["officer"]["full_name"]

        # 1) Generate and Store Token from Officer Desk
        create_resp = client.post(
            "/api/officer/tokens",
            headers={"X-Officer-Token": off_token},
            json={
                "citizen_name": "Ganesh Moorthy",
                "citizen_phone": "+919876599999",
                "district": "Coimbatore",
                "ward": "Ward 12",
                "department": "Water Board",
                "urgency": "HIGH",
                "landmark": "Near Bus Stop",
                "description": "Severe pipeline leak flooding road",
                "officer_notes": "Walk-in grievance registered at Coimbatore Water Desk",
            },
        )
        assert create_resp.status_code == 200
        created_data = create_resp.json()
        assert created_data["ok"] is True
        token_id = created_data["token_id"]
        assert token_id.startswith("JV-2026-")
        assert created_data["ticket"]["assigned_officer"] == off_name
        assert created_data["ticket"]["ward"] == "Ward 12"

        # 2) Verify ticket automatically synced to Ganesh's user DB
        me_resp = client.get("/api/auth/citizen/me", headers={"X-Citizen-Token": cit_token})
        assert me_resp.status_code == 200
        my_tids = [t["tracking_id"] for t in me_resp.json()["my_tickets"]]
        assert token_id in my_tids

        # 3) Check Token History Desk
        hist_resp = client.get("/api/officer/tokens/history", headers={"X-Officer-Token": off_token})
        assert hist_resp.status_code == 200
        hist_data = hist_resp.json()
        assert hist_data["stats"]["total"] >= 1
        assert hist_data["stats"]["officer_desk"] >= 1
        token_entry = next(t for t in hist_data["tokens"] if t["tracking_id"] == token_id)
        assert token_entry["source"] == "officer_desk"
        assert token_entry["source_label"] == "Admin / Officer Desk"
        assert token_entry["citizen_name"] == "Ganesh Moorthy"
        assert len(token_entry["audit_log"]) >= 1

        # 4) Filter by source_type=officer_desk
        off_hist_resp = client.get(
            "/api/officer/tokens/history?source_type=officer_desk",
            headers={"X-Officer-Token": off_token},
        )
        assert off_hist_resp.status_code == 200
        assert all(t["source"] == "officer_desk" for t in off_hist_resp.json()["tokens"])

        # 5) Update ticket stage and verify full timeline endpoint
        client.patch(
            f"/api/officer/tickets/{token_id}",
            headers={"X-Officer-Token": off_token},
            json={"status": "IN_PROGRESS", "officer_notes": "Repair team dispatched"},
        )

        single_hist_resp = client.get(
            f"/api/officer/tokens/{token_id}/history",
            headers={"X-Officer-Token": off_token},
        )
        assert single_hist_resp.status_code == 200
        single_data = single_hist_resp.json()
        assert single_data["token_id"] == token_id
        assert len(single_data["audit_log"]) >= 2
        actions = [e["action"] for e in single_data["audit_log"]]
        assert any("Token" in a and "stored" in a for a in actions)
        assert any("IN_PROGRESS" in a for a in actions)

    get_settings.cache_clear()


def test_officer_token_desk_auth_scoping_clustering_and_user_sync(tmp_path: Path, monkeypatch):
    """
    Verify security, scoping, cluster persistence, and user_<id>.db sync for Officer Token Desk:
    - 401 on missing or invalid X-Officer-Token across POST /tokens, GET /tokens/history, GET /tokens/{id}/history.
    - 403 cross-district denial for single-district officer on /tokens/{id}/history, while admin (ALL) gets 200.
    - cluster_count is genuinely committed and persisted in central tickets DB after duplicate ward/dept tokens.
    - Token created with citizen_phone matching a registered citizen syncs into user_<id>.db.
    """
    import sqlite3

    db_file = tmp_path / "m13_token_sec.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # Register citizen in Coimbatore
        reg_resp = client.post(
            "/api/auth/citizen/register",
            json={
                "user_id": "sita_cb",
                "password": "pass1234",
                "phone": "+919800112233",
                "full_name": "Sita Raman",
                "district": "Coimbatore",
            },
        )
        assert reg_resp.status_code == 200
        cit_id = reg_resp.json()["citizen"]["id"]
        cit_token = reg_resp.json()["session_token"]

        # Log in Coimbatore officer, Chennai officer, and Admin
        coim_tok = client.post(
            "/api/auth/officer/login",
            json={"officer_id": "coimbatore_off", "password": "demo123"},
        ).json()["officer_token"]
        chen_tok = client.post(
            "/api/auth/officer/login",
            json={"officer_id": "chennai_off", "password": "demo123"},
        ).json()["officer_token"]
        admin_tok = client.post(
            "/api/auth/officer/login",
            json={"officer_id": "admin", "password": "admin123"},
        ).json()["officer_token"]

        # 1) Missing & invalid tokens rejected with 401 on POST /tokens and GET /tokens/history
        for headers in ({}, {"X-Officer-Token": "invalid-fake-token"}):
            r_post = client.post(
                "/api/officer/tokens",
                headers=headers,
                json={
                    "district": "Coimbatore",
                    "ward": "Ward 19",
                    "department": "Water Board",
                    "description": "Unauthorized token attempt",
                },
            )
            assert r_post.status_code == 401

            r_hist = client.get("/api/officer/tokens/history", headers=headers)
            assert r_hist.status_code == 401

        # 2) Create Chennai token as Chennai officer
        r_chen_create = client.post(
            "/api/officer/tokens",
            headers={"X-Officer-Token": chen_tok},
            json={
                "citizen_name": "Karthik V",
                "district": "Chennai",
                "ward": "Ward 22",
                "department": "Electricity Board",
                "urgency": "HIGH",
                "description": "Transformer feeder trip in Ward 22",
            },
        )
        assert r_chen_create.status_code == 200
        chen_token_id = r_chen_create.json()["token_id"]

        # 3) Missing & invalid tokens rejected with 401 on GET /tokens/{id}/history
        assert client.get(f"/api/officer/tokens/{chen_token_id}/history").status_code == 401
        assert (
            client.get(
                f"/api/officer/tokens/{chen_token_id}/history",
                headers={"X-Officer-Token": "forged-token-999"},
            ).status_code
            == 401
        )

        # 4) Cross-district denial (403) for Coimbatore officer; State Admin (ALL) succeeds (200)
        r_cross = client.get(
            f"/api/officer/tokens/{chen_token_id}/history",
            headers={"X-Officer-Token": coim_tok},
        )
        assert r_cross.status_code == 403

        r_admin = client.get(
            f"/api/officer/tokens/{chen_token_id}/history",
            headers={"X-Officer-Token": admin_tok},
        )
        assert r_admin.status_code == 200
        assert r_admin.json()["token_id"] == chen_token_id

        # 5) Cluster count persistence across two duplicate ward/department tokens via POST /tokens
        t1_resp = client.post(
            "/api/officer/tokens",
            headers={"X-Officer-Token": coim_tok},
            json={
                "citizen_name": "Sita Raman",
                "citizen_phone": "+919800112233",
                "district": "Coimbatore",
                "ward": "Ward 19",
                "department": "Water Board",
                "category": "Pipeline Burst",
                "urgency": "HIGH",
                "description": "First Ward 19 water leak report",
            },
        )
        assert t1_resp.status_code == 200
        tid_1 = t1_resp.json()["token_id"]
        assert t1_resp.json()["ticket"]["cluster_count"] == 1

        t2_resp = client.post(
            "/api/officer/tokens",
            headers={"X-Officer-Token": coim_tok},
            json={
                "citizen_name": "Walk-in Neighbor",
                "district": "Coimbatore",
                "ward": "Ward 19",
                "department": "Water Board",
                "category": "Pipeline Burst",
                "urgency": "CRITICAL",
                "description": "Second Ward 19 water leak report",
            },
        )
        assert t2_resp.status_code == 200
        tid_2 = t2_resp.json()["token_id"]
        assert t2_resp.json()["ticket"]["cluster_count"] == 2

        # Verify cluster_count == 2 is genuinely persisted in SQLite and via history endpoint
        hist_t1 = client.get(
            f"/api/officer/tokens/{tid_1}/history",
            headers={"X-Officer-Token": coim_tok},
        )
        assert hist_t1.status_code == 200
        assert hist_t1.json()["ticket"]["cluster_count"] == 2

        with sqlite3.connect(str(db_file)) as conn:
            rows = conn.execute(
                "SELECT tracking_id, cluster_count FROM tickets WHERE tracking_id IN (?, ?)",
                (tid_1, tid_2),
            ).fetchall()
            counts = {r[0]: r[1] for r in rows}
            assert counts[tid_1] == 2
            assert counts[tid_2] == 2

        # 6) Verify citizen user_<id>.db synced for tid_1 created via officer token desk
        me_resp = client.get("/api/auth/citizen/me", headers={"X-Citizen-Token": cit_token})
        assert me_resp.status_code == 200
        assert any(t["tracking_id"] == tid_1 for t in me_resp.json()["my_tickets"])
        assert me_resp.json()["civic_credit"]["total_points"] == 10

        user_db_file = tmp_path / "users" / f"user_{cit_id}.db"
        assert user_db_file.exists()
        with sqlite3.connect(str(user_db_file)) as uconn:
            urow = uconn.execute(
                "SELECT status, ward, department FROM user_tickets WHERE tracking_id = ?",
                (tid_1,),
            ).fetchone()
            assert urow == ("SUBMITTED", "Ward 19", "Water Board")

    get_settings.cache_clear()


def test_auth_edge_cases_citizen_me_reconcile_and_google_dup_phone(tmp_path: Path, monkeypatch):
    """
    Verify Challenger auth edge cases:
    1. GET /api/auth/citizen/me reconciles stale user_<id>.db rows with authoritative central tickets.
    2. POST /api/auth/citizen/google returns 409 Conflict (not 500) on an already-registered phone.
    """
    import sqlite3

    db_file = tmp_path / "m13_auth_edges.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # 1) Register citizen & create ticket
        reg_resp = client.post(
            "/api/auth/citizen/register",
            json={
                "user_id": "edge_user1",
                "password": "password123",
                "phone": "+919822220002",
                "full_name": "Edge Citizen",
                "district": "Coimbatore",
            },
        )
        assert reg_resp.status_code == 200
        cit_id = reg_resp.json()["citizen"]["id"]
        cit_token = reg_resp.json()["session_token"]

        t_resp = client.post(
            "/api/text/interact",
            headers={"X-Citizen-Token": cit_token},
            json={"text": "Ward 8 near Post Office drainage blocked", "language": "en"},
        )
        assert t_resp.status_code == 200
        tid = t_resp.json()["tracking_id"]

        # Confirm initial user_<id>.db state is SUBMITTED (10 points)
        me_init = client.get("/api/auth/citizen/me", headers={"X-Citizen-Token": cit_token})
        assert me_init.status_code == 200
        assert me_init.json()["civic_credit"]["total_points"] == 10

        # Simulate out-of-band / central DB state advance leaving user_<id>.db stale
        with sqlite3.connect(str(db_file)) as conn:
            conn.execute(
                """
                UPDATE tickets
                SET status = 'RESOLVED',
                    reopen_count = 1,
                    assigned_officer = 'Er. Priya Nair',
                    officer_notes = 'Central DB authoritative fix',
                    updated_at = '2026-11-29T14:00:00+00:00'
                WHERE tracking_id = ?
                """,
                (tid,),
            )
            conn.commit()

        # GET /api/auth/citizen/me must reconcile stale user_<id>.db row and update civic_credit
        me_reconciled = client.get("/api/auth/citizen/me", headers={"X-Citizen-Token": cit_token})
        assert me_reconciled.status_code == 200
        rec_data = me_reconciled.json()
        rec_ticket = next(t for t in rec_data["my_tickets"] if t["tracking_id"] == tid)
        assert rec_ticket["status"] == "RESOLVED"
        assert rec_ticket["reopen_count"] == 1
        assert rec_ticket["assigned_officer"] == "Er. Priya Nair"
        assert rec_ticket["officer_notes"] == "Central DB authoritative fix"
        assert rec_data["civic_credit"]["total_points"] == 35
        assert rec_data["civic_credit"]["stage_counts"]["RESOLVED"] == 1

        # Verify user_<id>.db file itself was reconciled on disk
        user_db_file = tmp_path / "users" / f"user_{cit_id}.db"
        with sqlite3.connect(str(user_db_file)) as uconn:
            urow = uconn.execute(
                "SELECT status, reopen_count, assigned_officer, officer_notes FROM user_tickets WHERE tracking_id = ?",
                (tid,),
            ).fetchone()
            assert urow == ("RESOLVED", 1, "Er. Priya Nair", "Central DB authoritative fix")

        # 2) Google auth with an already-registered phone must return 409 (not 500 IntegrityError)
        dup_google = client.post(
            "/api/auth/citizen/google",
            json={
                "email": "new.google.user@example.com",
                "full_name": "Duplicate Phone User",
                "district": "Chennai",
                "phone": "+919822220002",
            },
        )
        assert dup_google.status_code == 409

    get_settings.cache_clear()
