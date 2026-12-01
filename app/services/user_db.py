"""Per-citizen isolated SQLite database for personal complaints and Civic Credit scoring."""

from pathlib import Path
from typing import Any

import aiosqlite

from app.config import get_settings


def get_user_db_path(citizen_id: int) -> Path:
    """Return the per-citizen SQLite database path under data/users/user_<id>.db."""
    users_dir = Path(get_settings().database_path).parent / "users"
    users_dir.mkdir(parents=True, exist_ok=True)
    return users_dir / f"user_{citizen_id}.db"


async def _ensure_user_schema(db: aiosqlite.Connection) -> None:
    """Create the user_tickets table if it does not exist."""
    await db.execute(
        """
        CREATE TABLE IF NOT EXISTS user_tickets (
            tracking_id TEXT PRIMARY KEY,
            district TEXT NOT NULL,
            department TEXT NOT NULL,
            category TEXT NOT NULL,
            ward TEXT NOT NULL,
            landmark TEXT,
            urgency TEXT NOT NULL,
            status TEXT NOT NULL,
            english_translation TEXT NOT NULL,
            cleaned_transcript TEXT NOT NULL,
            assigned_officer TEXT,
            officer_notes TEXT,
            reopen_count INTEGER NOT NULL DEFAULT 0,
            sla_deadline TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )


async def upsert_user_ticket(citizen_id: int, ticket_dict: dict[str, Any]) -> None:
    """Insert or update a ticket record in the citizen's personal SQLite database."""
    db_path = get_user_db_path(citizen_id)
    db = await aiosqlite.connect(str(db_path))
    try:
        await _ensure_user_schema(db)
        await db.execute(
            """
            INSERT INTO user_tickets (
                tracking_id, district, department, category, ward, landmark,
                urgency, status, english_translation, cleaned_transcript,
                assigned_officer, officer_notes, reopen_count, sla_deadline,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(tracking_id) DO UPDATE SET
                district = excluded.district,
                department = excluded.department,
                category = excluded.category,
                ward = excluded.ward,
                landmark = excluded.landmark,
                urgency = excluded.urgency,
                status = excluded.status,
                english_translation = excluded.english_translation,
                cleaned_transcript = excluded.cleaned_transcript,
                assigned_officer = excluded.assigned_officer,
                officer_notes = excluded.officer_notes,
                reopen_count = excluded.reopen_count,
                sla_deadline = excluded.sla_deadline,
                updated_at = excluded.updated_at
            """,
            (
                ticket_dict["tracking_id"],
                ticket_dict.get("district", "Coimbatore"),
                ticket_dict["department"],
                ticket_dict["category"],
                ticket_dict["ward"],
                ticket_dict.get("landmark"),
                ticket_dict["urgency"],
                ticket_dict["status"],
                ticket_dict["english_translation"],
                ticket_dict["cleaned_transcript"],
                ticket_dict.get("assigned_officer"),
                ticket_dict.get("officer_notes"),
                int(ticket_dict.get("reopen_count") or 0),
                ticket_dict["sla_deadline"],
                ticket_dict["created_at"],
                ticket_dict["updated_at"],
            ),
        )
        await db.commit()
    finally:
        await db.close()


async def get_user_tickets(citizen_id: int) -> list[dict[str, Any]]:
    """Fetch all tickets stored in the citizen's personal SQLite database."""
    db_path = get_user_db_path(citizen_id)
    if not db_path.exists():
        return []
    db = await aiosqlite.connect(str(db_path))
    db.row_factory = aiosqlite.Row
    try:
        await _ensure_user_schema(db)
        async with db.execute(
            "SELECT * FROM user_tickets ORDER BY created_at DESC"
        ) as cur:
            rows = await cur.fetchall()
        return [dict(r) for r in rows]
    finally:
        await db.close()


async def get_user_credit_summary(citizen_id: int, kyc_verified: bool) -> dict[str, Any]:
    """Compute Civic Credit points, badge tier, and stage counts from the citizen's personal DB."""
    tickets = await get_user_tickets(citizen_id)
    stage_counts = {
        "SUBMITTED": 0,
        "IN_PROGRESS": 0,
        "PENDING_VERIFY": 0,
        "RESOLVED": 0,
        "REOPENED_DISPUTE": 0,
        "ESCALATED_NODAL": 0,
    }
    for t in tickets:
        st = t.get("status", "SUBMITTED")
        stage_counts[st] = stage_counts.get(st, 0) + 1

    total_tickets = len(tickets)
    resolved_count = stage_counts["RESOLVED"]
    kyc_bonus = 50 if kyc_verified else 0
    total_points = (total_tickets * 10) + (resolved_count * 25) + kyc_bonus

    if total_points >= 150:
        badge_tier = "Gold"
    elif total_points >= 75:
        badge_tier = "Silver"
    else:
        badge_tier = "Bronze"

    return {
        "citizen_id": citizen_id,
        "total_points": total_points,
        "badge_tier": badge_tier,
        "kyc_bonus": kyc_bonus,
        "total_tickets": total_tickets,
        "stage_counts": stage_counts,
    }
