"""Cloudflare D1 HTTP Query API client for cloud database persistence & sync."""

import httpx

from app.config import Settings, get_settings


async def d1_query(
    sql: str,
    params: list | None = None,
    settings: Settings | None = None,
) -> dict | None:
    """Execute a parameterized SQL query against Cloudflare D1 via REST API."""
    cfg = settings or get_settings()
    if not (
        cfg._is_set(cfg.cloudflare_account_id)
        and cfg._is_set(cfg.cloudflare_d1_database_id)
        and cfg._is_set(cfg.cloudflare_api_token)
    ):
        return None

    url = (
        f"https://api.cloudflare.com/client/v4/accounts/{cfg.cloudflare_account_id}"
        f"/d1/database/{cfg.cloudflare_d1_database_id}/query"
    )
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            url,
            headers={
                "Authorization": f"Bearer {cfg.cloudflare_api_token}",
                "Content-Type": "application/json",
            },
            json={"sql": sql, "params": params or []},
        )
        resp.raise_for_status()
        return resp.json()


async def init_d1_schema(settings: Settings | None = None) -> bool:
    """Create the 6 JanVaani tables inside Cloudflare D1 if configured."""
    statements = [
        """CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT, tracking_id TEXT UNIQUE NOT NULL,
            citizen_name TEXT, phone_hash TEXT, original_transcript TEXT NOT NULL,
            cleaned_transcript TEXT NOT NULL, self_corrections_json TEXT NOT NULL DEFAULT '[]',
            english_translation TEXT NOT NULL, detected_language TEXT NOT NULL DEFAULT 'en',
            department TEXT NOT NULL, category TEXT NOT NULL, ward TEXT NOT NULL,
            landmark TEXT, urgency TEXT NOT NULL DEFAULT 'MEDIUM',
            status TEXT NOT NULL DEFAULT 'SUBMITTED', reopen_count INTEGER NOT NULL DEFAULT 0,
            cluster_key TEXT NOT NULL, cluster_count INTEGER NOT NULL DEFAULT 1,
            sla_deadline TEXT NOT NULL, assigned_officer TEXT, officer_notes TEXT,
            evidence_photo_path TEXT, evidence_audio_path TEXT,
            audit_log_json TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );""",
        """CREATE TABLE IF NOT EXISTS sessions (
            session_id TEXT PRIMARY KEY, intent TEXT NOT NULL DEFAULT 'grievance',
            current_slots_json TEXT NOT NULL DEFAULT '{}', missing_slots_json TEXT NOT NULL DEFAULT '[]',
            conversation_history_json TEXT NOT NULL DEFAULT '[]', language TEXT NOT NULL DEFAULT 'auto',
            ephemeral INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL
        );""",
        """CREATE TABLE IF NOT EXISTS schemes (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL,
            ministry TEXT NOT NULL, category TEXT NOT NULL,
            eligibility_rules_json TEXT NOT NULL DEFAULT '{}', benefit_summary TEXT NOT NULL,
            required_documents_json TEXT NOT NULL DEFAULT '[]', state_scope TEXT NOT NULL DEFAULT 'ALL',
            statutory_fee INTEGER NOT NULL DEFAULT 0, sla_days INTEGER NOT NULL DEFAULT 15
        );""",
        """CREATE TABLE IF NOT EXISTS households (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ward_id TEXT NOT NULL,
            phone_hash TEXT UNIQUE NOT NULL, profile_json TEXT NOT NULL DEFAULT '{}',
            life_event_triggers_json TEXT NOT NULL DEFAULT '[]', last_vouch_at TEXT
        );""",
        """CREATE TABLE IF NOT EXISTS vigilance_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ward TEXT NOT NULL,
            office_type TEXT NOT NULL, officer_role TEXT NOT NULL,
            demanded_amount INTEGER NOT NULL, service_type TEXT NOT NULL, created_at TEXT NOT NULL
        );""",
        """CREATE TABLE IF NOT EXISTS officer_briefings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL,
            officer_id TEXT NOT NULL, ward TEXT NOT NULL, title TEXT NOT NULL,
            summary TEXT NOT NULL, linked_ticket_ids_json TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL
        );""",
    ]
    for stmt in statements:
        res = await d1_query(stmt, settings=settings)
        if res is None:
            return False
    return True
