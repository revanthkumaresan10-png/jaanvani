"""Citizen ticket lookup, anti-paper-closure verification, ward audit, and bilingual PDF endpoints."""

import json

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import Response

from app.database import get_connection, hash_phone, utc_now_iso
from app.models import CitizenVerifyRequest, TicketOut, WardVouchRequest
from app.services.civic_brain import _row_to_ticket
from app.services.pdf_service import generate_grievance_pdf, generate_npci_correction_pdf
from app.services.user_db import get_user_credit_summary, upsert_user_ticket

router = APIRouter(prefix="/api/tickets", tags=["tickets"])


@router.get("/npci-correction/pdf")
async def download_npci_pdf(
    citizen_name: str = "Citizen",
    ward: str = "Ward 14",
    issue: str = "Aadhaar-ABPS-NPCI Bank Seeding Mismatch",
) -> Response:
    """Stream a pre-filled NPCI / e-KYC correction PDF."""
    pdf_bytes = generate_npci_correction_pdf(citizen_name, ward, issue)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="JanVaani_NPCI_Correction.pdf"'},
    )


@router.get("/{tracking_id}", response_model=TicketOut)
async def get_ticket(tracking_id: str) -> TicketOut:
    """Fetch a single ticket by tracking ID (e.g., JV-2026-4021)."""
    db = await get_connection()
    try:
        async with db.execute(
            "SELECT * FROM tickets WHERE tracking_id = ?", (tracking_id.upper(),)
        ) as cur:
            row = await cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Ticket {tracking_id} not found")
        return _row_to_ticket(row)
    finally:
        await db.close()


@router.get("/{tracking_id}/pdf")
async def download_ticket_pdf(tracking_id: str) -> Response:
    """Generate and stream the official bilingual petition PDF for a ticket."""
    db = await get_connection()
    try:
        async with db.execute(
            "SELECT * FROM tickets WHERE tracking_id = ?", (tracking_id.upper(),)
        ) as cur:
            row = await cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Ticket {tracking_id} not found")
        ticket = _row_to_ticket(row)
    finally:
        await db.close()

    pdf_bytes = generate_grievance_pdf(ticket)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{ticket.tracking_id}.pdf"'},
    )


@router.post("/{tracking_id}/verify")
async def citizen_verify_ticket(
    tracking_id: str,
    req: CitizenVerifyRequest,
    x_citizen_token: str | None = Header(default=None),
) -> dict:
    """
    Citizen closed-loop verification on PENDING_VERIFY tickets:
    - confirmed=True -> RESOLVED
    - confirmed=False -> increments reopen_count (max 2 REOPENED_DISPUTE, 3rd -> ESCALATED_NODAL)
    """
    db = await get_connection()
    try:
        async with db.execute(
            "SELECT * FROM tickets WHERE tracking_id = ?", (tracking_id.upper(),)
        ) as cur:
            row = await cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Ticket {tracking_id} not found")

        if x_citizen_token:
            async with db.execute(
                "SELECT id FROM citizens WHERE session_token = ?", (x_citizen_token,)
            ) as cur:
                crow = await cur.fetchone()
            if not crow:
                raise HTTPException(status_code=401, detail="Invalid citizen session")
            if row["citizen_id"] is not None and crow["id"] != row["citizen_id"]:
                raise HTTPException(status_code=403, detail="Ticket belongs to another citizen")

        audit = json.loads(row["audit_log_json"] or "[]")
        reopen_count = int(row["reopen_count"] or 0)
        assigned_officer = row["assigned_officer"]

        if req.confirmed:
            new_status = "RESOLVED"
            audit.append({
                "ts": utc_now_iso(),
                "actor": "citizen_voice_verify",
                "action": "Citizen confirmed resolution -> Ticket RESOLVED",
            })
        else:
            reopen_count += 1
            if reopen_count > 2:
                new_status = "ESCALATED_NODAL"
                assigned_officer = "Senior District Nodal Officer"
                action = f"Dispute #{reopen_count} exceeded cap -> ESCALATED_NODAL"
            else:
                new_status = "REOPENED_DISPUTE"
                action = f"Citizen disputed closure (reopen #{reopen_count}): {req.feedback_text or 'Issue unresolved'}"
            audit.append({"ts": utc_now_iso(), "actor": "citizen_voice_verify", "action": action})

        await db.execute(
            """
            UPDATE tickets
            SET status = ?, reopen_count = ?, assigned_officer = ?, audit_log_json = ?, updated_at = ?
            WHERE tracking_id = ?
            """,
            (new_status, reopen_count, assigned_officer, json.dumps(audit), utc_now_iso(), tracking_id.upper()),
        )
        await db.commit()

        async with db.execute("SELECT * FROM tickets WHERE tracking_id = ?", (tracking_id.upper(),)) as cur:
            updated = _row_to_ticket(await cur.fetchone())

        civic_credit = None
        if updated.citizen_id is not None:
            await upsert_user_ticket(updated.citizen_id, updated.model_dump())
            async with db.execute(
                "SELECT kyc_verified FROM citizens WHERE id = ?", (updated.citizen_id,)
            ) as cur:
                kyc_row = await cur.fetchone()
            civic_credit = await get_user_credit_summary(
                updated.citizen_id,
                bool(kyc_row["kyc_verified"]) if kyc_row else False,
            )

        resp = {"ticket": updated}
        if civic_credit is not None:
            resp["civic_credit"] = civic_credit
        return resp
    finally:
        await db.close()


@router.post("/{tracking_id}/ward-vouch")
async def ward_neighbor_vouch(tracking_id: str, req: WardVouchRequest) -> dict:
    """
    3-neighbor anti-collusion ward audit:
    Requires 3 distinct household phone hashes in the same ward.
    """
    db = await get_connection()
    try:
        async with db.execute(
            "SELECT * FROM tickets WHERE tracking_id = ?", (tracking_id.upper(),)
        ) as cur:
            row = await cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Ticket {tracking_id} not found")

        if req.ward.strip().lower() != row["ward"].strip().lower():
            raise HTTPException(status_code=400, detail="Ward mismatch: neighbor vouch must come from the same ward")

        p_hash = hash_phone(req.household_phone)
        audit = json.loads(row["audit_log_json"] or "[]")

        # Anti-collusion: deduplicate household hash per ticket
        existing_hashes = {e.get("vouch_hash") for e in audit if e.get("vouch_hash")}
        if p_hash in existing_hashes:
            raise HTTPException(status_code=409, detail="This household has already vouched for this ticket")

        audit.append({
            "ts": utc_now_iso(),
            "actor": "ward_neighbor_audit",
            "vouch_hash": p_hash,
            "still_broken": req.still_broken,
            "action": f"Ward neighbor vouch recorded ({'still broken' if req.still_broken else 'fixed'})",
        })

        broken_vouches = sum(1 for e in audit if e.get("vouch_hash") and e.get("still_broken"))
        new_status = row["status"]
        reopen_count = int(row["reopen_count"] or 0)
        if broken_vouches >= 3 and row["status"] in ("PENDING_VERIFY", "RESOLVED"):
            reopen_count += 1
            new_status = "ESCALATED_NODAL" if reopen_count > 2 else "REOPENED_DISPUTE"

        await db.execute(
            """
            UPDATE tickets
            SET status = ?, reopen_count = ?, audit_log_json = ?, updated_at = ?
            WHERE tracking_id = ?
            """,
            (new_status, reopen_count, json.dumps(audit), utc_now_iso(), tracking_id.upper()),
        )
        await db.commit()

        async with db.execute("SELECT * FROM tickets WHERE tracking_id = ?", (tracking_id.upper(),)) as cur:
            updated = _row_to_ticket(await cur.fetchone())
        if updated.citizen_id is not None:
            await upsert_user_ticket(updated.citizen_id, updated.model_dump())
        return {"ticket": updated, "broken_vouches": broken_vouches}
    finally:
        await db.close()
