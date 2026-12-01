"""Wispr Flow adapter: MCP officer field-briefing sync and gated REST status."""

import json

import aiosqlite

from app.config import Settings, get_settings
from app.database import utc_now_iso


def get_wispr_rest_status(settings: Settings | None = None) -> str:
    """Report status of optional partner Wispr Voice Interface API."""
    cfg = settings or get_settings()
    if cfg._is_set(cfg.wispr_api_key):
        return "configured (partner REST/WS)"
    return "key not set (using Wispr Dictation Bar + MCP + Multi-Model STT)"


async def sync_officer_briefing(
    db: aiosqlite.Connection,
    officer_id: str,
    ward: str,
    title: str,
    summary: str,
    source: str = "wispr_mcp",
) -> dict:
    """
    Persist a field inspector briefing (imported from Wispr Flow MCP Notetaker/Scratchpad)
    and automatically link it to open tickets in the same ward.
    """
    async with db.execute(
        "SELECT tracking_id FROM tickets WHERE LOWER(ward) = LOWER(?) AND status != 'RESOLVED'",
        (ward,),
    ) as cur:
        linked_ids = [r["tracking_id"] for r in await cur.fetchall()]

    now = utc_now_iso()
    cur = await db.execute(
        """
        INSERT INTO officer_briefings
            (source, officer_id, ward, title, summary, linked_ticket_ids_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (source, officer_id, ward, title, summary, json.dumps(linked_ids), now),
    )
    await db.commit()
    return {
        "id": cur.lastrowid,
        "source": source,
        "officer_id": officer_id,
        "ward": ward,
        "title": title,
        "summary": summary,
        "linked_ticket_ids": linked_ids,
        "created_at": now,
    }
