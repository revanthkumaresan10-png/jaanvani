"""Async SQLite database initialization, schema, clustering, and demo seed data."""

import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import aiosqlite

from app.config import get_settings


def utc_now_iso() -> str:
    """Return current UTC ISO-8601 timestamp."""
    return datetime.now(timezone.utc).isoformat()


def hash_phone(phone: str) -> str:
    """One-way privacy-preserving hash for phone/household deduplication."""
    return hashlib.sha256(phone.strip().encode("utf-8")).hexdigest()[:16]


def compute_cluster_key(ward: str, department: str, category: str = "") -> str:
    """Deterministic cluster key grouping duplicate grievances by (ward, department)."""
    norm = lambda s: (s or "general").strip().lower().replace(" ", "_")
    return f"{norm(ward)}::{norm(department)}"


def sla_hours_for_urgency(urgency: str) -> int:
    """Return SLA hours target by urgency tier."""
    return {"CRITICAL": 4, "HIGH": 24, "MEDIUM": 72, "LOW": 168}.get(urgency, 72)


async def get_db_path() -> Path:
    """Ensure parent directory exists and return SQLite file path."""
    path = Path(get_settings().database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


async def get_connection(db_path: Path | None = None) -> aiosqlite.Connection:
    """Open an aiosqlite connection with Row factory enabled."""
    target = db_path or await get_db_path()
    conn = await aiosqlite.connect(str(target))
    conn.row_factory = aiosqlite.Row
    return conn


async def generate_tracking_id(db: aiosqlite.Connection) -> str:
    """Generate a unique JV-2026-XXXX tracking identifier."""
    for _ in range(25):
        code = random.randint(1000, 9999)
        candidate = f"JV-2026-{code}"
        async with db.execute(
            "SELECT 1 FROM tickets WHERE tracking_id = ?", (candidate,)
        ) as cur:
            if await cur.fetchone() is None:
                return candidate
    return f"JV-2026-{int(datetime.now(timezone.utc).timestamp()) % 100000}"


async def refresh_cluster_counts(db: aiosqlite.Connection, cluster_key: str) -> int:
    """Recalculate and persist cluster_count for all open/active tickets sharing cluster_key."""
    async with db.execute(
        "SELECT COUNT(*) AS cnt FROM tickets WHERE cluster_key = ?", (cluster_key,)
    ) as cur:
        row = await cur.fetchone()
        count = int(row["cnt"]) if row else 1
    await db.execute(
        "UPDATE tickets SET cluster_count = ? WHERE cluster_key = ?",
        (count, cluster_key),
    )
    return count


async def init_db(db_path: Path | None = None) -> None:
    """Create all 6 JanVaani tables and seed realistic demo data if empty."""
    db = await get_connection(db_path)
    try:
        await db.executescript(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tracking_id TEXT UNIQUE NOT NULL,
                citizen_name TEXT,
                phone_hash TEXT,
                citizen_phone TEXT,
                original_transcript TEXT NOT NULL,
                cleaned_transcript TEXT NOT NULL,
                self_corrections_json TEXT NOT NULL DEFAULT '[]',
                english_translation TEXT NOT NULL,
                detected_language TEXT NOT NULL DEFAULT 'en',
                department TEXT NOT NULL,
                category TEXT NOT NULL,
                district TEXT NOT NULL DEFAULT 'Coimbatore',
                ward TEXT NOT NULL,
                landmark TEXT,
                urgency TEXT NOT NULL DEFAULT 'MEDIUM',
                status TEXT NOT NULL DEFAULT 'SUBMITTED',
                reopen_count INTEGER NOT NULL DEFAULT 0,
                cluster_key TEXT NOT NULL,
                cluster_count INTEGER NOT NULL DEFAULT 1,
                sla_deadline TEXT NOT NULL,
                citizen_id INTEGER,
                assigned_officer TEXT,
                officer_notes TEXT,
                evidence_photo_path TEXT,
                evidence_audio_path TEXT,
                audit_log_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                intent TEXT NOT NULL DEFAULT 'grievance',
                current_slots_json TEXT NOT NULL DEFAULT '{}',
                missing_slots_json TEXT NOT NULL DEFAULT '[]',
                conversation_history_json TEXT NOT NULL DEFAULT '[]',
                language TEXT NOT NULL DEFAULT 'auto',
                ephemeral INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS schemes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                ministry TEXT NOT NULL,
                category TEXT NOT NULL,
                eligibility_rules_json TEXT NOT NULL DEFAULT '{}',
                benefit_summary TEXT NOT NULL,
                required_documents_json TEXT NOT NULL DEFAULT '[]',
                state_scope TEXT NOT NULL DEFAULT 'ALL',
                statutory_fee INTEGER NOT NULL DEFAULT 0,
                sla_days INTEGER NOT NULL DEFAULT 15
            );

            CREATE TABLE IF NOT EXISTS households (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ward_id TEXT NOT NULL,
                phone_hash TEXT UNIQUE NOT NULL,
                profile_json TEXT NOT NULL DEFAULT '{}',
                life_event_triggers_json TEXT NOT NULL DEFAULT '[]',
                last_vouch_at TEXT
            );

            CREATE TABLE IF NOT EXISTS vigilance_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ward TEXT NOT NULL,
                office_type TEXT NOT NULL,
                officer_role TEXT NOT NULL,
                demanded_amount INTEGER NOT NULL,
                service_type TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS officer_briefings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                officer_id TEXT NOT NULL,
                ward TEXT NOT NULL,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                linked_ticket_ids_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS citizens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT UNIQUE,
                password_hash TEXT,
                phone TEXT UNIQUE,
                phone_hash TEXT,
                google_email TEXT UNIQUE,
                full_name TEXT,
                district TEXT NOT NULL DEFAULT 'Coimbatore',
                kyc_verified INTEGER NOT NULL DEFAULT 0,
                kyc_last4 TEXT,
                session_token TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS officers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                officer_id TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL,
                district TEXT NOT NULL,
                department TEXT NOT NULL,
                session_token TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS otp_codes (
                phone TEXT PRIMARY KEY,
                code TEXT NOT NULL,
                expires_at TEXT NOT NULL
            );
            """
        )
        # Safe additive migrations for existing local DBs
        for alter_sql in (
            "ALTER TABLE tickets ADD COLUMN district TEXT NOT NULL DEFAULT 'Coimbatore'",
            "ALTER TABLE tickets ADD COLUMN citizen_id INTEGER",
            "ALTER TABLE tickets ADD COLUMN citizen_phone TEXT",
            "ALTER TABLE citizens ADD COLUMN user_id TEXT",
            "ALTER TABLE citizens ADD COLUMN password_hash TEXT",
        ):
            try:
                await db.execute(alter_sql)
            except Exception:
                pass
        await _seed_schemes(db)
        await _seed_tickets(db)
        await _seed_households_and_vigilance(db)
        await _seed_officers(db)
        await db.commit()
    finally:
        await db.close()


async def _seed_schemes(db: aiosqlite.Connection) -> None:
    """Seed 12 real Indian welfare schemes idempotently."""
    async with db.execute("SELECT COUNT(*) AS cnt FROM schemes") as cur:
        if (await cur.fetchone())["cnt"] > 0:
            return

    schemes = [
        ("PM-KISAN Samman Nidhi", "Ministry of Agriculture", "Agriculture",
         {"occupation": ["farmer", "kisan"], "max_age": 120},
         "Rs 6,000/year direct bank transfer in three Rs 2,000 installments to landholding farmer families.",
         ["Aadhaar Card", "Land Ownership Record (Khatauni)", "NPCI-Seeded Bank Passbook"], "ALL", 0, 15),
        ("Ayushman Bharat (PM-JAY)", "Ministry of Health", "Healthcare",
         {"bpl": True},
         "Rs 5 lakh/family/year cashless secondary and tertiary hospitalization cover at empaneled hospitals.",
         ["Aadhaar Card", "Ration Card / SECC ID", "Family ID"], "ALL", 0, 7),
        ("Indira Gandhi National Old Age Pension (IGNOAPS)", "Ministry of Rural Development", "Pension",
         {"min_age": 60, "bpl": True},
         "Monthly pension of Rs 1,000 to Rs 1,500 (Central + State share) for BPL citizens aged 60+.",
         ["Aadhaar Card", "Age Proof", "BPL Ration Card", "Bank Account"], "ALL", 0, 15),
        ("MGNREGA Wage & Job Card Guarantee", "Ministry of Rural Development", "Employment",
         {"occupation": ["laborer", "worker", "farmer", "mazdoor"]},
         "100 days guaranteed wage employment per rural household per year with direct ABPS bank payment.",
         ["MGNREGA Job Card", "Aadhaar Card (ABPS Linked)", "Bank Passbook"], "ALL", 0, 15),
        ("NFSA Ration Card (One Nation One Ration)", "Dept of Food & Public Distribution", "Food Security",
         {"bpl": True},
         "Free/subsidized monthly food grains (5 kg/person) via biometric e-POS at any Fair Price Shop.",
         ["Aadhaar Card", "Address Proof", "Family Member Details"], "ALL", 0, 14),
        ("PM Awas Yojana (Gramin / Urban)", "Ministry of Housing", "Housing",
         {"bpl": True},
         "Financial assistance of Rs 1.2 lakh to Rs 2.5 lakh for pucca house construction.",
         ["Aadhaar Card", "Job Card / Income Certificate", "Land Document", "Bank Passbook"], "ALL", 0, 30),
        ("PM Ujjwala Yojana 2.0", "Ministry of Petroleum", "Clean Energy",
         {"bpl": True, "gender": "female"},
         "Deposit-free LPG gas connection plus first refill and stove free for adult women in BPL households.",
         ["Aadhaar Card", "Ration Card", "Bank Account"], "ALL", 0, 7),
        ("PM Mudra Yojana (Shishu / Kishore)", "Ministry of Finance", "Small Business",
         {"occupation": ["vendor", "shopkeeper", "artisan", "business"]},
         "Collateral-free micro-business loans from Rs 50,000 up to Rs 10 lakh for street vendors and MSMEs.",
         ["Aadhaar Card", "PAN Card", "Business Address Proof", "Bank Statement"], "ALL", 0, 15),
        ("PM SVANidhi Street Vendor Micro-Credit", "Ministry of Housing & Urban Affairs", "Small Business",
         {"occupation": ["vendor", "hawker"]},
         "Working capital loan starting at Rs 10,000 with 7% interest subsidy and digital cashback.",
         ["Aadhaar Card", "Vending Certificate / ULB LoR", "Bank Account"], "ALL", 0, 10),
        ("PM Fasal Bima Yojana (Crop Insurance)", "Ministry of Agriculture", "Agriculture",
         {"occupation": ["farmer", "kisan"]},
         "Comprehensive crop loss insurance against drought, flood, hailstorm, and unseasonal rain.",
         ["Aadhaar Card", "Land Record / Sowing Certificate", "Bank Account"], "ALL", 0, 21),
        ("Tamil Nadu Chief Minister Kalaignar Magalir Urimai", "Govt of Tamil Nadu", "Women Welfare",
         {"state": "TN", "gender": "female", "min_age": 21},
         "Rs 1,000/month direct financial assistance for eligible women heads of households in Tamil Nadu.",
         ["Aadhaar Card", "TN Ration Card", "Bank Passbook"], "TN", 0, 15),
        ("PM Matru Vandana Yojana (Maternity Benefit)", "Ministry of Women & Child Development", "Maternal Health",
         {"gender": "female", "event": "child_birth"},
         "Rs 5,000 to Rs 6,000 direct cash incentive for pregnant and lactating mothers.",
         ["Aadhaar Card", "MCP Mother-Child Card", "Bank Passbook"], "ALL", 0, 15),
    ]

    for s in schemes:
        await db.execute(
            """
            INSERT INTO schemes
                (name, ministry, category, eligibility_rules_json, benefit_summary,
                 required_documents_json, state_scope, statutory_fee, sla_days)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (s[0], s[1], s[2], json.dumps(s[3]), s[4], json.dumps(s[5]), s[6], s[7], s[8]),
        )


async def _seed_tickets(db: aiosqlite.Connection) -> None:
    """Seed 6 realistic civic tickets across 3 wards with an active Ward 14 cluster."""
    async with db.execute("SELECT COUNT(*) AS cnt FROM tickets") as cur:
        if (await cur.fetchone())["cnt"] > 0:
            return

    now = datetime.now(timezone.utc)
    samples = [
        ("JV-2026-4021", "Ramesh Kumar", "+919800000001",
         "Ward 14 mein Gandhi Nagar school ke paas 4 din se paani nahi aa raha, pipe toot gaya hai",
         "Ward 14 mein Gandhi Nagar school ke paas 4 din se paani nahi aa raha, pipe toot gaya hai",
         [], "Water pipeline broken near Gandhi Nagar school in Ward 14; no water supply for 4 days.",
         "hi", "Water Board", "Pipeline Burst", "Ward 14", "Gandhi Nagar School",
         "CRITICAL", "SUBMITTED", 4),
        ("JV-2026-4022", "Lakshmi Devi", "+919800000002",
         "Gandhi Nagar Ward 14 mein paani ki line phat gayi hai subah se",
         "Gandhi Nagar Ward 14 mein paani ki line phat gayi hai subah se",
         [], "Water line burst in Gandhi Nagar Ward 14 since morning.",
         "hi", "Water Board", "Pipeline Burst", "Ward 14", "Gandhi Nagar Main Road",
         "HIGH", "IN_PROGRESS", 24),
        ("JV-2026-4023", "Suresh Yadav", "+919800000003",
         "Ward 12 nahi sorry Ward 14 mein paani bilkul band hai tanki ke paas",
         "Ward 14 mein paani bilkul band hai tanki ke paas",
         [{"original": "Ward 12", "corrected": "Ward 14"}],
         "Complete water outage near overhead tank in Ward 14.",
         "hi", "Water Board", "Pipeline Burst", "Ward 14", "Overhead Water Tank",
         "CRITICAL", "SUBMITTED", 4),
        ("JV-2026-4024", "Murugan S", "+919800000004",
         "Ward 7 bus stand pakkam street light velai seyyala",
         "Ward 7 bus stand pakkam street light velai seyyala",
         [], "Street light not working near Ward 7 bus stand.",
         "ta", "Electricity Board", "Streetlight Outage", "Ward 7", "Bus Stand Road",
         "MEDIUM", "PENDING_VERIFY", 72),
        ("JV-2026-4025", "Anita Sharma", "+919800000005",
         "Ward 3 market ke paas kachra gaadi 5 din se nahi aayi",
         "Ward 3 market ke paas kachra gaadi 5 din se nahi aayi",
         [], "Garbage collection vehicle has not visited Ward 3 market for 5 days.",
         "hi", "Municipal Sanitation", "Waste Collection", "Ward 3", "Sabzi Mandi Market",
         "HIGH", "SUBMITTED", 24),
        ("JV-2026-4026", "Venkatesh R", "+919800000006",
         "Ward 7 transformer lo sparks vastunnayi",
         "Ward 7 transformer lo sparks vastunnayi",
         [], "Electrical sparks coming out of transformer in Ward 7.",
         "te", "Electricity Board", "Transformer Hazard", "Ward 7", "Primary Health Center",
         "CRITICAL", "IN_PROGRESS", 4),
    ]

    affected_clusters: set[str] = set()
    for t in samples:
        (
            tid, cname, phone, orig, cleaned, corrs, eng, lang,
            dept, cat, ward, landmark, urgency, status, sla_h
        ) = t
        ckey = compute_cluster_key(ward, dept, cat)
        affected_clusters.add(ckey)
        created = (now - timedelta(hours=2)).isoformat()
        deadline = (now + timedelta(hours=sla_h)).isoformat()
        audit = [{"ts": created, "actor": "citizen_voice", "action": f"Ticket {tid} filed via voice"}]
        officer = "Er. Priya Nair (Water Works)" if dept == "Water Board" else "JE Vikram Rao"
        district = "Coimbatore" if ward == "Ward 14" else ("Chennai" if ward == "Ward 7" else "Bengaluru")
        await db.execute(
            """
            INSERT INTO tickets (
                tracking_id, citizen_name, phone_hash, original_transcript,
                cleaned_transcript, self_corrections_json, english_translation,
                detected_language, department, category, district, ward, landmark,
                urgency, status, reopen_count, cluster_key, cluster_count,
                sla_deadline, assigned_officer, officer_notes,
                audit_log_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 1, ?, ?, ?, ?, ?, ?)
            """,
            (
                tid, cname, hash_phone(phone), orig, cleaned, json.dumps(corrs),
                eng, lang, dept, cat, district, ward, landmark, urgency, status,
                ckey, deadline, officer, None, json.dumps(audit), created, created,
            ),
        )

    for ckey in affected_clusters:
        await refresh_cluster_counts(db, ckey)


async def _seed_households_and_vigilance(db: aiosqlite.Connection) -> None:
    """Seed sample citizen households (Once-Only profiles) and anonymized vigilance data."""
    async with db.execute("SELECT COUNT(*) AS cnt FROM households") as cur:
        if (await cur.fetchone())["cnt"] == 0:
            households = [
                ("Ward 14", hash_phone("+919800000010"),
                 {"name": "Meenakshi", "age": 59, "occupation": "farmer", "state": "TN", "bpl": True, "gender": "female"},
                 []),
                ("Ward 14", hash_phone("+919800000011"),
                 {"name": "Ramprasad", "age": 42, "occupation": "laborer", "state": "UP", "bpl": True, "gender": "male"},
                 []),
                ("Ward 7", hash_phone("+919800000012"),
                 {"name": "Kavitha", "age": 29, "occupation": "vendor", "state": "TN", "bpl": False, "gender": "female"},
                 []),
            ]
            for h in households:
                await db.execute(
                    """
                    INSERT INTO households (ward_id, phone_hash, profile_json, life_event_triggers_json)
                    VALUES (?, ?, ?, ?)
                    """,
                    (h[0], h[1], json.dumps(h[2]), json.dumps(h[3])),
                )

    async with db.execute("SELECT COUNT(*) AS cnt FROM vigilance_reports") as cur:
        if (await cur.fetchone())["cnt"] == 0:
            now = utc_now_iso()
            await db.execute(
                """
                INSERT INTO vigilance_reports (ward, office_type, officer_role, demanded_amount, service_type, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                ("Ward 14", "Block Ration Office", "External Broker / Agent", 500, "Ration Card eKYC", now),
            )


async def _seed_officers(db: aiosqlite.Connection) -> None:
    """Seed district-wise officer credentials (password: demo123)."""
    async with db.execute("SELECT COUNT(*) AS cnt FROM officers") as cur:
        if (await cur.fetchone())["cnt"] > 0:
            return
    pw_hash = hash_phone("demo123")
    now = utc_now_iso()
    officers = [
        ("coimbatore_off", pw_hash, "Er. Priya Nair", "Coimbatore", "Water & Municipal Desk"),
        ("chennai_off", pw_hash, "JE Muruganandam", "Chennai", "Electricity & Civic Desk"),
        ("madurai_off", pw_hash, "Smt. Kavitha R", "Madurai", "District Collectorate Desk"),
        ("bengaluru_off", pw_hash, "Sri. Vikram Rao", "Bengaluru", "BBMP Grievance Desk"),
        ("delhi_off", pw_hash, "Sh. Rajesh Sharma", "Delhi", "MCD Public Grievance Desk"),
        ("admin", hash_phone("admin123"), "State Nodal Admin", "ALL", "All-District Vigilance & Escalation"),
    ]
    for o in officers:
        await db.execute(
            """
            INSERT INTO officers (officer_id, password_hash, full_name, district, department, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (*o, now),
        )
