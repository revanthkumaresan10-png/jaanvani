CREATE TABLE tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tracking_id TEXT UNIQUE NOT NULL,
                citizen_name TEXT,
                phone_hash TEXT,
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
            , citizen_phone TEXT);
CREATE TABLE sqlite_sequence(name,seq);
CREATE TABLE sessions (
                session_id TEXT PRIMARY KEY,
                intent TEXT NOT NULL DEFAULT 'grievance',
                current_slots_json TEXT NOT NULL DEFAULT '{}',
                missing_slots_json TEXT NOT NULL DEFAULT '[]',
                conversation_history_json TEXT NOT NULL DEFAULT '[]',
                language TEXT NOT NULL DEFAULT 'auto',
                ephemeral INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );
CREATE TABLE schemes (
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
CREATE TABLE households (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ward_id TEXT NOT NULL,
                phone_hash TEXT UNIQUE NOT NULL,
                profile_json TEXT NOT NULL DEFAULT '{}',
                life_event_triggers_json TEXT NOT NULL DEFAULT '[]',
                last_vouch_at TEXT
            );
CREATE TABLE vigilance_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ward TEXT NOT NULL,
                office_type TEXT NOT NULL,
                officer_role TEXT NOT NULL,
                demanded_amount INTEGER NOT NULL,
                service_type TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
CREATE TABLE officer_briefings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                officer_id TEXT NOT NULL,
                ward TEXT NOT NULL,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                linked_ticket_ids_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL
            );
CREATE TABLE citizens (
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
CREATE TABLE officers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                officer_id TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL,
                district TEXT NOT NULL,
                department TEXT NOT NULL,
                session_token TEXT,
                created_at TEXT NOT NULL
            );
CREATE TABLE otp_codes (
                phone TEXT PRIMARY KEY,
                code TEXT NOT NULL,
                expires_at TEXT NOT NULL
            );
