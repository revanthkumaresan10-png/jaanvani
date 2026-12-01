# JanVaani — Voice-First Civic & Welfare OS for Bharat

**Scaler × Wispr: Build Out Loud 2026 (Round 2 Prototype)**  
**Theme:** Public Infrastructure and Civic Services

JanVaani replaces complex, English-first government portals with a **zero-typing, multilingual voice conversation** (Hindi, Hinglish, Tamil, Telugu, Kannada, English) — featuring mid-sentence self-correction resolution, anti-bribe statutory fee transparency, bilingual PDF petition generation, and an **Anti-Paper-Closure Verification Lock** that prevents officers from closing tickets without citizen confirmation.

---

## Quick Start (Docker Compose — Zero Keys Required)

JanVaani starts and works out of the box with **no `.env` file and no secret API keys**:

```bash
docker compose up --build
```

Open **[http://localhost:8000](http://localhost:8000)** in your browser.  
Unconfigured providers cleanly display **`key not set`** in the top status bar while the core voice flow runs via **Browser Web Speech + Deterministic Civic Router**.

### Local Development (Python + `uv`)

```bash
uv sync
uv run uvicorn app.main:app --reload
```

Run the full 10-module test suite:

```bash
uv run pytest -v
```

---

## Environment Variables (`.env.example`)

Copy `.env.example` to `.env` only if you want to enable external cloud AI/voice models locally. **Never commit real API keys.**

| Variable | Default / Placeholder | Purpose | When Unset |
| :--- | :--- | :--- | :--- |
| `GEMINI_API_KEY` | *(empty)* | Google `gemini-3.8-flash` multimodal audio STT + structured JSON Civic Brain | Shows `key not set`; uses Deterministic Civic Router |
| `SARVAM_API_KEY` | *(empty)* | Sarvam AI `saaras:v4` (22 Indic langs STT) & `bulbul:v4-flash` TTS | Shows `key not set`; falls back to Gemini/Groq/Edge-TTS/Browser |
| `GROQ_API_KEY` | *(empty)* | Groq `whisper-large-v3-turbo` fast STT fallback | Shows `key not set`; skipped in failover chain |
| `WISPR_API_KEY` | *(empty)* | Optional gated partner Wispr Voice Interface API | Shows `key not set`; uses Wispr Dictation Bar + Multi-Model STT |
| `WISPR_MCP_URL` | `https://api.wisprflow.ai/connect/mcp` | Read-only Officer Field Briefing MCP endpoint | Ready for Officer Dashboard sync |
| `DATABASE_PATH` | `./data/janvaani.db` | SQLite database path | Auto-created & seeded on startup |
| `APP_ENV` | `development` | Runtime environment label | Defaults to `development` |

---

## Top 10 Implemented Features

1. **Anti-Paper-Closure Verification Lock:** Officers marking a ticket resolved move it to `PENDING_VERIFY`; only citizen voice confirmation locks it `RESOLVED`. Disputes reopen (`REOPENED_DISPUTE`) up to 2 times before escalating to `ESCALATED_NODAL` (+ anti-collusion 3-neighbor ward vouch).
2. **Dialect & Code-Mix Self-Correction Engine:** Resolves mid-sentence edits (*"Ward 12, nahi sorry Ward 14"*) with a live **Heard vs Cleaned** diff chip.
3. **Multimodal Photo Evidence Triage (EXIF Scrubbed):** Strips GPS/device EXIF PII via Pillow while escalating critical electrical/water hazards.
4. **Zero-Data 2G Missed-Call Bridge Simulator:** `POST /api/telephony/missed-call` simulates toll-free feature-phone voice callback + SMS receipt.
5. **Voice eKYC Medic:** Diagnoses Aadhaar-Job Card-NPCI ABPS mismatches and generates a pre-filled **NPCI Correction PDF**.
6. **Dalaal-Proof Fee & Ephemeral Bribe Shield:** Speaks `Official Fee: Rs 0` upfront; anonymous PII-free `POST /api/vigilance/bribe-report`.
7. **Proactive Life-Event Benefit Push:** Simulates `turned_60` / `crop_loss` unlocks across 12 seeded Indian welfare schemes.
8. **Wispr Flow Hands-Free Dictation Bar + Officer MCP Sync:** Auto-submits dictated text on 1.2s pause + links field briefings to ward tickets.
9. **Geo-Ward Duplicate Cluster & SLA Radar:** Groups `(ward, department)` reports and surfaces Red Cluster Alerts on the Officer Dashboard.
10. **Conversational Slot-Filling + Bilingual Official PDF:** Uses `fpdf2` + `uharfbuzz` + bundled Noto Indic `.ttf` fonts for clean Hindi/Tamil/Telugu/Kannada petitions.

---

## 3-Minute YouTube Demo Script

1. **0:00–0:25:** Show `http://localhost:8000` running in Zero-Key/Live mode — highlight single-tap mic & Wispr Flow Dictation Bar.
2. **0:25–1:05:** Speak/dictate *"Ward 12, nahi sorry Ward 14 mein 4 din se paani nahi aa raha"* → show **Ward 12 → Ward 14** diff chip, missing landmark voice prompt → reply *"Gandhi Nagar school ke paas"* → get `JV-2026-XXXX` + spoken `Rs 0` fee + download Bilingual PDF.
3. **1:05–1:55:** Switch to **Officer Triage Dashboard** → show Ward 14 Red Cluster Alert → click **Mark Done** (shows **Anti-Paper-Closure Lock** moving to `PENDING_VERIFY`) → sync a Wispr Field Briefing.
4. **1:55–2:35:** Switch back to Citizen tab → demonstrate **Dispute / Confirm Fixed**, **Simulate Life Event: Turned 60**, and **2G Missed-Call Simulator**.
5. **2:35–2:55:** Recap architecture, multi-model circuit breaker failover, and 100k-scale readiness.
