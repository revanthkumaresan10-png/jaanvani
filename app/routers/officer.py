"""Officer Triage Dashboard endpoints with ward clustering and anti-paper-closure lock."""

from datetime import datetime, timedelta, timezone
import json

from fastapi import APIRouter, Header, HTTPException

from app.database import (
    compute_cluster_key,
    generate_tracking_id,
    get_connection,
    hash_phone,
    refresh_cluster_counts,
    sla_hours_for_urgency,
    utc_now_iso,
)
from app.models import OfficerTicketUpdate, OfficerTokenCreate, TicketOut, WisprSyncRequest
from app.services.civic_brain import _row_to_ticket
from app.services.user_db import upsert_user_ticket
from app.services.wispr_adapter import sync_officer_briefing

router = APIRouter(prefix="/api/officer", tags=["officer"])


_TICKET_WITH_CITIZEN_SELECT = """
    SELECT
        t.*,
        c.user_id AS citizen_user_id,
        COALESCE(t.citizen_phone, c.phone) AS citizen_phone,
        c.google_email AS citizen_email,
        c.full_name AS citizen_account_name,
        c.kyc_verified AS citizen_kyc_verified,
        c.district AS citizen_district
    FROM tickets t
    LEFT JOIN citizens c ON t.citizen_id = c.id
"""


@router.get("/tickets")
async def list_officer_tickets(
    department: str | None = None,
    urgency: str | None = None,
    status: str | None = None,
    ward: str | None = None,
    district: str | None = None,
    search: str | None = None,
    citizen_only: bool = False,
    x_officer_token: str | None = Header(default=None),
) -> dict:
    """List civic tickets with citizen attribution, ward cluster alerts, and triage KPIs."""
    db = await get_connection()
    try:
        scoped_district = district
        if x_officer_token:
            async with db.execute(
                "SELECT district FROM officers WHERE session_token = ?", (x_officer_token,)
            ) as cur:
                orow = await cur.fetchone()
            if not orow:
                raise HTTPException(status_code=401, detail="Invalid officer session")
            scoped_district = district if orow["district"] == "ALL" else orow["district"]

        query = f"{_TICKET_WITH_CITIZEN_SELECT} WHERE 1=1"
        params: list[str] = []
        if scoped_district:
            query += " AND LOWER(t.district) = LOWER(?)"
            params.append(scoped_district)
        if department:
            query += " AND t.department = ?"
            params.append(department)
        if urgency:
            query += " AND t.urgency = ?"
            params.append(urgency)
        if status and status.strip().upper() != "ALL":
            st_norm = status.strip().upper()
            if st_norm == "NEW":
                query += " AND t.status = 'SUBMITTED'"
            elif st_norm == "REOPENED":
                query += " AND t.status IN ('REOPENED_DISPUTE', 'ESCALATED_NODAL')"
            else:
                query += " AND t.status = ?"
                params.append(st_norm)
        if ward:
            query += " AND t.ward = ?"
            params.append(ward)
        if citizen_only:
            query += " AND t.citizen_id IS NOT NULL"
        if search and search.strip():
            like = f"%{search.strip().lower()}%"
            query += (
                " AND (LOWER(t.tracking_id) LIKE ?"
                " OR LOWER(COALESCE(t.citizen_name, c.full_name, '')) LIKE ?"
                " OR LOWER(COALESCE(c.user_id, '')) LIKE ?"
                " OR LOWER(COALESCE(c.phone, '')) LIKE ?"
                " OR LOWER(t.ward) LIKE ?"
                " OR LOWER(t.department) LIKE ?"
                " OR LOWER(t.english_translation) LIKE ?)"
            )
            params.extend([like, like, like, like, like, like, like])
        query += """
            ORDER BY
                CASE WHEN t.status = 'RESOLVED' THEN 1 ELSE 0 END ASC,
                CASE t.status
                    WHEN 'REOPENED_DISPUTE' THEN 1
                    WHEN 'ESCALATED_NODAL' THEN 1
                    WHEN 'SUBMITTED' THEN 2
                    WHEN 'IN_PROGRESS' THEN 3
                    WHEN 'PENDING_VERIFY' THEN 4
                    ELSE 5
                END ASC,
                CASE t.urgency WHEN 'CRITICAL' THEN 1 WHEN 'HIGH' THEN 2 WHEN 'MEDIUM' THEN 3 ELSE 4 END ASC,
                t.id DESC
        """

        async with db.execute(query, params) as cur:
            rows = await cur.fetchall()
        tickets: list[TicketOut] = [_row_to_ticket(r) for r in rows]

        # Compute active ward cluster alerts (count >= 2) within scope
        c_query = """
            SELECT cluster_key, ward, department, COUNT(*) AS report_count
            FROM tickets
            WHERE status != 'RESOLVED'
        """
        c_params: list[str] = []
        if scoped_district:
            c_query += " AND LOWER(district) = LOWER(?)"
            c_params.append(scoped_district)
        c_query += " GROUP BY cluster_key HAVING COUNT(*) >= 2 ORDER BY report_count DESC"

        async with db.execute(c_query, c_params) as cur:
            clusters = [
                {
                    "cluster_key": r["cluster_key"],
                    "ward": r["ward"],
                    "department": r["department"],
                    "report_count": r["report_count"],
                }
                for r in await cur.fetchall()
            ]

        k_query = "SELECT status, urgency FROM tickets"
        k_params: list[str] = []
        if scoped_district:
            k_query += " WHERE LOWER(district) = LOWER(?)"
            k_params.append(scoped_district)
        async with db.execute(k_query, k_params) as cur:
            all_rows = await cur.fetchall()

        kpis = {
            "total": len(all_rows),
            "submitted": sum(1 for r in all_rows if r["status"] == "SUBMITTED"),
            "in_progress": sum(1 for r in all_rows if r["status"] == "IN_PROGRESS"),
            "critical": sum(1 for r in all_rows if r["urgency"] == "CRITICAL" and r["status"] != "RESOLVED"),
            "pending_verify": sum(1 for r in all_rows if r["status"] == "PENDING_VERIFY"),
            "reopened": sum(1 for r in all_rows if r["status"] == "REOPENED_DISPUTE"),
            "escalated": sum(1 for r in all_rows if r["status"] == "ESCALATED_NODAL"),
            "resolved": sum(1 for r in all_rows if r["status"] == "RESOLVED"),
        }

        return {"tickets": tickets, "clusters": clusters, "kpis": kpis}
    finally:
        await db.close()


@router.patch("/tickets/{tracking_id}")
async def update_officer_ticket(
    tracking_id: str,
    payload: OfficerTicketUpdate,
    x_officer_token: str | None = Header(default=None),
) -> dict:
    """
    Update ticket triage status.
    ANTI-PAPER-CLOSURE LOCK: Officers cannot jump directly to RESOLVED;
    marking resolved moves the ticket to PENDING_VERIFY for citizen confirmation.
    """
    db = await get_connection()
    try:
        orow = None
        if x_officer_token:
            async with db.execute(
                "SELECT officer_id, full_name, district FROM officers WHERE session_token = ?",
                (x_officer_token,),
            ) as cur:
                orow = await cur.fetchone()
            if not orow:
                raise HTTPException(status_code=401, detail="Invalid officer session")

        async with db.execute(
            "SELECT * FROM tickets WHERE tracking_id = ?", (tracking_id.upper(),)
        ) as cur:
            row = await cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Ticket {tracking_id} not found")

        if orow and orow["district"] != "ALL":
            if (row["district"] or "").strip().lower() != orow["district"].strip().lower():
                raise HTTPException(status_code=403, detail="Ticket belongs to another district")

        requested_status = payload.status
        enforced_status = "PENDING_VERIFY" if requested_status == "RESOLVED" else requested_status
        lock_applied = requested_status == "RESOLVED"

        effective_officer = payload.assigned_officer
        if not effective_officer and orow:
            existing_assigned = (row["assigned_officer"] or "").strip()
            if not existing_assigned or existing_assigned.endswith("Desk") or existing_assigned.startswith("District Officer"):
                effective_officer = orow["full_name"]

        actor = (
            payload.assigned_officer
            or (orow["full_name"] if orow else None)
            or row["assigned_officer"]
            or "officer"
        )

        audit = json.loads(row["audit_log_json"] or "[]")
        audit.append(
            {
                "ts": utc_now_iso(),
                "actor": actor,
                "action": (
                    "Officer marked work done -> locked to PENDING_VERIFY awaiting citizen voice check"
                    if lock_applied
                    else f"Status updated to {enforced_status}"
                ),
            }
        )

        await db.execute(
            """
            UPDATE tickets
            SET status = ?,
                assigned_officer = COALESCE(?, assigned_officer),
                officer_notes = COALESCE(?, officer_notes),
                audit_log_json = ?,
                updated_at = ?
            WHERE tracking_id = ?
            """,
            (
                enforced_status,
                effective_officer,
                payload.officer_notes,
                json.dumps(audit),
                utc_now_iso(),
                tracking_id.upper(),
            ),
        )
        await db.commit()

        async with db.execute(
            f"{_TICKET_WITH_CITIZEN_SELECT} WHERE t.tracking_id = ?", (tracking_id.upper(),)
        ) as cur:
            updated = _row_to_ticket(await cur.fetchone())

        if updated.citizen_id is not None:
            await upsert_user_ticket(updated.citizen_id, updated.model_dump())

        return {"ticket": updated, "anti_paper_closure_lock_applied": lock_applied}
    finally:
        await db.close()


@router.post("/wispr-sync")
async def wispr_sync(req: WisprSyncRequest) -> dict:
    """Import Wispr Flow MCP Notetaker/Scratchpad briefing and link to ward tickets."""
    db = await get_connection()
    try:
        return await sync_officer_briefing(
            db=db,
            officer_id=req.officer_id,
            ward=req.ward,
            title=req.title,
            summary=req.summary,
            source=req.source,
        )
    finally:
        await db.close()


@router.get("/briefings")
async def list_officer_briefings() -> dict:
    """List synced field briefings for the Officer Dashboard."""
    db = await get_connection()
    try:
        async with db.execute("SELECT * FROM officer_briefings ORDER BY id DESC LIMIT 20") as cur:
            rows = await cur.fetchall()
        briefings = [
            {
                "id": r["id"],
                "source": r["source"],
                "officer_id": r["officer_id"],
                "ward": r["ward"],
                "title": r["title"],
                "summary": r["summary"],
                "linked_ticket_ids": json.loads(r["linked_ticket_ids_json"] or "[]"),
                "created_at": r["created_at"],
            }
            for r in rows
        ]
        return {"briefings": briefings}
    finally:
        await db.close()


@router.post("/tokens")
async def create_officer_token(
    payload: OfficerTokenCreate,
    x_officer_token: str | None = Header(default=None),
) -> dict:
    """
    Directly register and store a civic grievance token from the Admin / Officer Desk.
    Generates a unique tracking token ID (JV-2026-XXXX), links to citizen record if phone provided,
    calculates ward clustering, and records audit history.
    """
    if not x_officer_token:
        raise HTTPException(status_code=401, detail="Officer authentication required")

    db = await get_connection()
    try:
        async with db.execute(
            "SELECT officer_id, full_name, district, department FROM officers WHERE session_token = ?",
            (x_officer_token,),
        ) as cur:
            orow = await cur.fetchone()
        if not orow:
            raise HTTPException(status_code=401, detail="Invalid officer session")

        # District scoping: enforce officer district unless state admin (ALL)
        district = payload.district
        if orow["district"] != "ALL":
            district = orow["district"]

        # Citizen account linkage if phone provided
        citizen_id: int | None = None
        phone_hash_val: str | None = None
        if payload.citizen_phone and payload.citizen_phone.strip():
            clean_phone = payload.citizen_phone.strip()
            phone_hash_val = hash_phone(clean_phone)
            async with db.execute(
                "SELECT id FROM citizens WHERE phone = ? OR phone_hash = ?",
                (clean_phone, phone_hash_val),
            ) as cur:
                crow = await cur.fetchone()
                if crow:
                    citizen_id = crow["id"]

        tracking_id = await generate_tracking_id(db)
        category = payload.category or "general"
        cluster_key = compute_cluster_key(payload.ward, payload.department, category)
        sla_hours = sla_hours_for_urgency(payload.urgency)
        sla_deadline = (datetime.now(timezone.utc) + timedelta(hours=sla_hours)).isoformat()
        now = utc_now_iso()

        officer_note = payload.officer_notes or f"Registered via Admin/Officer Grievance Token Desk by {orow['full_name']}"
        audit = [
            {
                "ts": now,
                "actor": f"{orow['full_name']} ({orow['officer_id']})",
                "action": f"Token {tracking_id} generated and stored by {orow['department']} Admin Desk",
                "source": "officer_desk",
                "notes": officer_note,
            }
        ]

        await db.execute(
            """
            INSERT INTO tickets (
                tracking_id, citizen_name, phone_hash, original_transcript, cleaned_transcript,
                self_corrections_json, english_translation, detected_language, department,
                category, district, ward, landmark, urgency, status, reopen_count,
                cluster_key, cluster_count, sla_deadline, citizen_id, assigned_officer,
                officer_notes, audit_log_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tracking_id,
                payload.citizen_name or "Walk-in Citizen",
                phone_hash_val,
                payload.description,
                payload.description,
                "[]",
                payload.description,
                "en",
                payload.department,
                category,
                district,
                payload.ward,
                payload.landmark,
                payload.urgency,
                "SUBMITTED",
                0,
                cluster_key,
                1,
                sla_deadline,
                citizen_id,
                orow["full_name"],
                officer_note,
                json.dumps(audit),
                now,
                now,
            ),
        )
        await refresh_cluster_counts(db, cluster_key)
        await db.commit()

        async with db.execute(
            f"{_TICKET_WITH_CITIZEN_SELECT} WHERE t.tracking_id = ?", (tracking_id,)
        ) as cur:
            row = await cur.fetchone()
            ticket = _row_to_ticket(row)

        if citizen_id:
            await upsert_user_ticket(citizen_id, ticket.model_dump())

        return {
            "ok": True,
            "token_id": tracking_id,
            "ticket": ticket,
            "message": f"Token {tracking_id} generated and stored successfully.",
        }
    finally:
        await db.close()


@router.get("/tokens/history")
async def list_token_history(
    source_type: str | None = None,  # "all", "officer_desk", "citizen"
    status: str | None = None,
    district: str | None = None,
    search: str | None = None,
    x_officer_token: str | None = Header(default=None),
) -> dict:
    """
    Retrieve token history and audit trail for the Admin / Officer Dashboard.
    Enables viewing all tokens raised by officers, walk-in citizens, or citizen portals,
    complete with timestamped stage histories.
    """
    if not x_officer_token:
        raise HTTPException(status_code=401, detail="Officer authentication required")

    db = await get_connection()
    try:
        async with db.execute(
            "SELECT officer_id, full_name, district, department FROM officers WHERE session_token = ?",
            (x_officer_token,),
        ) as cur:
            orow = await cur.fetchone()
        if not orow:
            raise HTTPException(status_code=401, detail="Invalid officer session")

        scoped_district = district if orow["district"] == "ALL" else orow["district"]

        query = f"{_TICKET_WITH_CITIZEN_SELECT} WHERE 1=1"
        params: list[str] = []

        if scoped_district:
            query += " AND LOWER(t.district) = LOWER(?)"
            params.append(scoped_district)

        if status and status.strip().upper() != "ALL":
            st_norm = status.strip().upper()
            if st_norm == "NEW":
                query += " AND t.status = 'SUBMITTED'"
            elif st_norm == "REOPENED":
                query += " AND t.status IN ('REOPENED_DISPUTE', 'ESCALATED_NODAL')"
            else:
                query += " AND t.status = ?"
                params.append(st_norm)

        if search and search.strip():
            like = f"%{search.strip().lower()}%"
            query += (
                " AND (LOWER(t.tracking_id) LIKE ?"
                " OR LOWER(COALESCE(t.citizen_name, c.full_name, '')) LIKE ?"
                " OR LOWER(COALESCE(c.user_id, '')) LIKE ?"
                " OR LOWER(COALESCE(c.phone, '')) LIKE ?"
                " OR LOWER(t.ward) LIKE ?"
                " OR LOWER(t.department) LIKE ?"
                " OR LOWER(t.english_translation) LIKE ?)"
            )
            params.extend([like, like, like, like, like, like, like])

        query += " ORDER BY t.id DESC"

        async with db.execute(query, params) as cur:
            rows = await cur.fetchall()

        history_items = []
        officer_token_count = 0
        citizen_token_count = 0
        resolved_count = 0

        for r in rows:
            audit = json.loads(r["audit_log_json"] or "[]")
            is_officer_desk = any(
                e.get("source") == "officer_desk"
                or "Admin/Officer" in (e.get("action") or "")
                or "Admin Desk" in (e.get("action") or "")
                for e in audit
            ) or (r["officer_notes"] and "Admin/Officer" in r["officer_notes"])

            if is_officer_desk:
                officer_token_count += 1
            else:
                citizen_token_count += 1

            if r["status"] == "RESOLVED":
                resolved_count += 1

            # Filter by source_type if requested
            if source_type == "officer_desk" and not is_officer_desk:
                continue
            if source_type == "citizen" and is_officer_desk:
                continue

            history_items.append({
                "tracking_id": r["tracking_id"],
                "source": "officer_desk" if is_officer_desk else "citizen_portal",
                "source_label": "Admin / Officer Desk" if is_officer_desk else "Citizen Voice Portal",
                "citizen_name": r["citizen_name"] or r["citizen_account_name"] or "Citizen",
                "citizen_user_id": r["citizen_user_id"],
                "citizen_phone": r["citizen_phone"],
                "citizen_kyc_verified": bool(r["citizen_kyc_verified"]) if r["citizen_kyc_verified"] is not None else False,
                "district": r["district"],
                "ward": r["ward"],
                "department": r["department"],
                "category": r["category"],
                "urgency": r["urgency"],
                "status": r["status"],
                "english_translation": r["english_translation"],
                "original_transcript": r["original_transcript"],
                "landmark": r["landmark"],
                "assigned_officer": r["assigned_officer"],
                "officer_notes": r["officer_notes"],
                "reopen_count": r["reopen_count"],
                "audit_log": audit,
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            })

        return {
            "tokens": history_items,
            "stats": {
                "total": len(rows),
                "officer_desk": officer_token_count,
                "citizen_submitted": citizen_token_count,
                "resolved": resolved_count,
            },
        }
    finally:
        await db.close()


@router.get("/tokens/{tracking_id}/history")
async def get_single_token_history(
    tracking_id: str,
    x_officer_token: str | None = Header(default=None),
) -> dict:
    """Retrieve complete chronological stage history & audit log for a single token."""
    if not x_officer_token:
        raise HTTPException(status_code=401, detail="Officer authentication required")

    db = await get_connection()
    try:
        async with db.execute(
            "SELECT officer_id, full_name, district, department FROM officers WHERE session_token = ?",
            (x_officer_token,),
        ) as cur:
            orow = await cur.fetchone()
        if not orow:
            raise HTTPException(status_code=401, detail="Invalid officer session token")

        async with db.execute(
            f"{_TICKET_WITH_CITIZEN_SELECT} WHERE t.tracking_id = ?", (tracking_id.upper(),)
        ) as cur:
            row = await cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Token {tracking_id} not found")

        if orow["district"] != "ALL":
            if (row["district"] or "").strip().lower() != orow["district"].strip().lower():
                raise HTTPException(status_code=403, detail="Token belongs to another district")

        audit = json.loads(row["audit_log_json"] or "[]")
        ticket = _row_to_ticket(row)
        return {
            "token_id": ticket.tracking_id,
            "ticket": ticket,
            "audit_log": audit,
            "created_at": ticket.created_at,
            "updated_at": ticket.updated_at,
        }
    finally:
        await db.close()
