"""Module 11 Integration Tests: Citizen Auth (OTP, Google, Optional KYC), Separate Officer Portal & District Routing."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def test_citizen_auth_kyc_and_district_officer_scoping(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "m11.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # 1. Separate /officer page loads cleanly
        r_off_page = client.get("/officer")
        assert r_off_page.status_code == 200
        assert "District Officer Portal" in r_off_page.text

        # 2. Citizen Phone OTP Send & Verify (Coimbatore)
        r_otp = client.post(
            "/api/auth/citizen/send-otp",
            json={"phone": "+919876500001", "district": "Coimbatore"},
        )
        assert r_otp.status_code == 200
        otp_code = r_otp.json()["demo_otp"]

        r_ver = client.post(
            "/api/auth/citizen/verify-otp",
            json={"phone": "+919876500001", "code": otp_code, "district": "Coimbatore"},
        )
        assert r_ver.status_code == 200
        c_token = r_ver.json()["session_token"]
        assert r_ver.json()["citizen"]["kyc_verified"] is False

        # 3. Optional Simple KYC Verification
        r_kyc = client.post(
            "/api/auth/citizen/kyc",
            headers={"X-Citizen-Token": c_token},
            json={"full_name": "Revanth Kumar", "aadhaar_last4": "4321"},
        )
        assert r_kyc.status_code == 200
        assert r_kyc.json()["citizen"]["kyc_verified"] is True

        # 4. Citizen raises complaint -> routed to Coimbatore & tied to citizen_id
        r_cmp = client.post(
            "/api/text/interact",
            headers={"X-Citizen-Token": c_token},
            json={"text": "Ward 14 near Bus Stand water pipe leak", "language": "en"},
        )
        assert r_cmp.status_code == 200
        tid = r_cmp.json()["tracking_id"]
        assert tid.startswith("JV-2026-")
        assert r_cmp.json()["ticket"]["district"] == "Coimbatore"

        # 5. Citizen personal dashboard shows their ticket
        r_me = client.get("/api/auth/citizen/me", headers={"X-Citizen-Token": c_token})
        assert r_me.status_code == 200
        assert any(t["tracking_id"] == tid for t in r_me.json()["my_tickets"])

        # 6. Coimbatore Officer sees it; Chennai Officer does NOT
        r_coim = client.post("/api/auth/officer/login", json={"officer_id": "coimbatore_off", "password": "demo123"})
        assert r_coim.status_code == 200
        coim_tok = r_coim.json()["officer_token"]

        r_chen = client.post("/api/auth/officer/login", json={"officer_id": "chennai_off", "password": "demo123"})
        assert r_chen.status_code == 200
        chen_tok = r_chen.json()["officer_token"]

        coim_tickets = client.get("/api/officer/tickets", headers={"X-Officer-Token": coim_tok}).json()["tickets"]
        chen_tickets = client.get("/api/officer/tickets", headers={"X-Officer-Token": chen_tok}).json()["tickets"]

        assert any(t["tracking_id"] == tid for t in coim_tickets)
        assert all(t["district"] == "Coimbatore" for t in coim_tickets)
        assert all(t["district"] == "Chennai" for t in chen_tickets)
        assert not any(t["tracking_id"] == tid for t in chen_tickets)

        # 7. Google Sign-In works in Zero-Key mode
        r_g = client.post(
            "/api/auth/citizen/google",
            json={"email": "priya@gmail.com", "full_name": "Priya", "district": "Chennai"},
        )
        assert r_g.status_code == 200
        assert r_g.json()["citizen"]["district"] == "Chennai"

        # 8. Citizen Register & Login with persistent User ID + Password
        r_reg = client.post(
            "/api/auth/citizen/register",
            json={
                "user_id": "arun99",
                "password": "mypassword",
                "phone": "+919900112233",
                "full_name": "Arun S",
                "district": "Madurai",
            },
        )
        assert r_reg.status_code == 200
        assert r_reg.json()["citizen"]["user_id"] == "arun99"

        r_log = client.post(
            "/api/auth/citizen/login",
            json={"user_id": "arun99", "password": "mypassword"},
        )
        assert r_log.status_code == 200
        assert r_log.json()["citizen"]["district"] == "Madurai"

        # 9. Admin login sees all districts
        r_adm = client.post("/api/auth/officer/login", json={"officer_id": "admin", "password": "admin123"})
        assert r_adm.status_code == 200
        adm_tickets = client.get(
            "/api/officer/tickets",
            headers={"X-Officer-Token": r_adm.json()["officer_token"]},
        ).json()["tickets"]
        assert len({t["district"] for t in adm_tickets}) >= 2

    get_settings.cache_clear()
