# JanVaani — Voice-First Civic & Welfare OS for Bharat (Implementation Plan)

## Goal Description

Build **JanVaani**, a production-grade, voice-first Civic Services & Public Welfare platform tailored for **Scaler × Wispr: Build Out Loud 2026 (Round 2: Nov 27–29, 2026)**.

Citizens across India face severe friction when accessing government services (CPGRAMS, municipal grievance portals, MyScheme, ration/pension offices) because existing portals are **text-heavy, English-first, and bureaucratically fragmented**. JanVaani replaces every form with a **zero-typing, multilingual voice conversation** across Hindi, Tamil, Telugu, Kannada, Hinglish/Tanglish, and English — while closing the loop with an **Officer Triage Dashboard** that translates, clusters, routes, and updates tickets in real time.

Because Wispr Flow's direct backend Voice Interface API is gated (approval-only), this architecture combines:
1. **Multimodal & Indic Voice AI Models** (**Gemini 3.8 Flash** native audio + **Sarvam AI `saaras:v4` / `bulbul:v4-flash`** + **Groq `whisper-large-v3-turbo`** + **Browser Web Speech fallback**) so every citizen can speak with zero installation.
2. **Wispr Flow Native Integration** via a dedicated **Wispr Flow Hands-Free Dictation Mode** (for live demo, rapid bilingual intake, and field officers) plus a **Wispr Flow MCP Briefing Connector** (`https://api.wisprflow.ai/connect/mcp`) on the Officer Dashboard.

---

## User Review Required

> [!IMPORTANT]
> **Runtime Discovery on Your Machine:** Checking your Mac environment showed **Python 3.15.2** (`/opt/homebrew/bin/python3`), **`uv`**, **`pip3`**, and **`brew`** are installed, while **`node` and `npm` are not currently installed**.
> Therefore, this plan recommends **Python FastAPI + Uvicorn + SQLite + Modern Single-Page Web UI (Tailwind + Web Audio API)** — which runs immediately on your machine with zero runtime installation, supports all AI SDKs cleanly, and deploys rapidly. If you prefer **Next.js (TypeScript)**, we can install Node via `brew install node` first.

> [!NOTE]
> **Wispr Flow Strategy Without a Public API Key:**
> - **Citizen Mode (Universal):** Uses browser microphone capture → **Gemini / Sarvam / Groq** STT + TTS so anyone can speak directly in the browser.
> - **Wispr Flow Mode (Hackathon Showcase):** Includes a dedicated **"Wispr Flow Live Dictation"** input bar (auto-submits on speech pause when triggered via your Wispr Flow hotkey) AND an **Officer MCP Briefing Panel** designed around `https://api.wisprflow.ai/connect/mcp`, plus a plug-in adapter (`wispr_adapter.py`) ready if partner API keys are granted later.

---

## Open Questions

1. **Stack Confirmation:** Approve the zero-friction **Python FastAPI + SQLite + Tailwind Web UI** stack (ready right now), or do you want us to run `brew install node` and build in **Next.js**?
2. **API Keys Available:** Which free-tier API keys will you add to `.env` today?
   - **Recommended Minimum (1 key):** `GEMINI_API_KEY` (handles audio transcription, self-correction cleanup, JSON extraction, translation, and scheme matching).
   - **Optional Boosters:** `SARVAM_API_KEY` (best-in-class Indic STT/TTS for Hinglish/Tamil/Telugu) and/or `GROQ_API_KEY` (ultra-fast Whisper fallback).
   - *(Note: The system will include a **Zero-Key Demo/Browser Fallback Mode** so the UI and flows still work even before keys are pasted.)*
3. **Round 2 Dashboard Alignment:** Have you checked the exact Round 2 problem statement on `hackos.scaler.com/wispr/`? If there are any specific mandatory fields or constraints in the Round 2 prompt, share them before we begin Step 1.

---

## Top 10 Winning Features

| # | Feature | Citizen / Officer Benefit | Why Judges Love It |
| :--- | :--- | :--- | :--- |
| **1** | **1-Tap Multilingual Voice Intake** | Speak naturally in Hindi, Tamil, Telugu, Kannada, Hinglish, or English with zero typing. | Directly targets the "India Runs on Voice" / Bharat accessibility mission. |
| **2** | **Smart Self-Correction & Filler Cleanup** | Resolves mid-sentence edits (*"Ward 12 — nahi sorry Ward 14"*) into `Ward 14` and strips *"umm/uhh"* fillers. | Highlights real-world messy human speech handling and shows a `"Before vs Cleaned"` chip. |
| **3** | **Live Conversational Slot-Filling** | Watches speech and fills form cards in real time; asks **by voice** only for missing fields (e.g., landmark or phone). | Eliminates form rejections without forcing users through rigid dropdowns. |
| **4** | **AI Department Auto-Router & Urgency Scorer** | Maps casual complaints (*"khamba gir gaya hai, current aa raha hai"*) → `Electricity Board` + `CRITICAL` priority. | Citizens never have to guess which government department owns an issue. |
| **5** | **Spoken Receipt + Formal Bilingual Letter (PDF)** | Speaks the Tracking ID (`JV-2026-XXXX`) aloud and generates a downloadable, formal English + regional grievance PDF. | Tangible real-world output ready for CPGRAMS, municipal offices, or RTI submission. |
| **6** | **Voice Grievance Status Tracker** | Ask *"Meri complaint JV-4029 ka kya hua?"* and hear live progress, assigned engineer, and expected SLA. | Closes the communication loop for non-literate or elderly citizens. |
| **7** | **Voice Welfare Scheme & Document Matcher** | Speak profile (*"62-year-old farmer from Tamil Nadu"*) → matches eligible schemes, explains benefits aloud, lists exact required docs. | Unlocks welfare discovery (MyScheme-style) for rural and first-time citizens. |
| **8** | **Officer Bilingual Triage & Cluster Dashboard** | Officers see regional audio/transcript, clean English translation, urgency badge, and **duplicate cluster alerts** (*"5 reports in Ward 14"*). | Gives judges a powerful "2nd screen" showing operational governance value. |
| **9** | **Wispr Flow Hands-Free Mode + Officer MCP Sync** | Supports Wispr Flow hotkey dictation directly into the AI command bar + syncs field inspector notes via Wispr MCP format. | Deep, authentic alignment with Wispr Flow's ecosystem despite gated REST keys. |
| **10** | **Multi-Model Failover & Offline-Resilient Demo Mode** | Automatic fallback chain (`Gemini/Sarvam → Groq Whisper → Browser Web Speech`) ensures zero crashes during live judging. | Guarantees a smooth 2-minute live pitch regardless of network/API hiccups. |

---

## Complete System Design & Architecture

### 1. High-Level System Architecture

```mermaid
flowchart TD
    Citizen["Citizen Browser / Mobile UI"] -->|"1-Tap Mic Audio (WebM/WAV)"| AudioCapture["Web Audio Recorder + VAD"]
    Citizen -->|"Wispr Flow Hotkey Dictation"| WisprBox["Wispr Dictation Bar (Auto-Submit on Pause)"]

    AudioCapture -->|"POST /api/voice/interact"| Gateway["FastAPI Backend Gateway"]
    WisprBox -->|"POST /api/text/interact"| Gateway

    subgraph VoicePipeline ["Multi-Model Voice & AI Pipeline"]
        STT["STT Router (Sarvam Saaras v4 -> Gemini Audio -> Groq Whisper -> Browser Fallback)"]
        Brain["Civic AI Brain (Gemini 3.8 Flash Structured JSON)"]
        TTS["TTS Router (Sarvam Bulbul v4 Flash -> Edge/Google TTS -> Browser SpeechSynthesis)"]
        STT --> Brain --> TTS
    end

    Gateway --> VoicePipeline
    Brain -->|"Read / Write Tickets & Clusters"| DB[("SQLite Database")]
    Brain -->|"Match Eligibility Rules"| Schemes[("Curated Indian Welfare Schemes KB")]
    Gateway -->|"Download Formal Letter"| PDFGen["PDF Grievance Generator"]

    Officer["Civic Officer Dashboard"] -->|"GET /api/officer/tickets"| Gateway
    Officer -->|"PATCH /api/officer/tickets/{id}"| Gateway
    Officer -->|"Sync Field Notes"| WisprMCP["Wispr MCP Connector (api.wisprflow.ai/connect/mcp)"]
```

### 2. Citizen Voice Interaction Sequence

```mermaid
sequenceDiagram
    actor C as Citizen
    participant UI as Citizen Voice UI
    participant API as FastAPI Gateway
    participant STT as Voice Input (Sarvam / Gemini / Wispr)
    participant LLM as Gemini 3.8 Flash (Civic Brain)
    participant TTS as Voice Output (Sarvam Bulbul / Browser TTS)
    participant DB as SQLite DB

    C->>UI: Speaks in Hindi/Tamil/Hinglish ("Ward 12... sorry Ward 14 mein paani nahi aa raha")
    UI->>API: Audio blob + current session_id + form_state
    API->>STT: Transcribe with Indic civic context terms
    STT-->>API: Cleaned text + detected_language ("hi")
    API->>LLM: Extract intent, resolve self-corrections, fill slots, detect missing info
    LLM-->>API: Structured JSON (intent=grievance, ward="Ward 14", dept="Water Board", missing=["landmark"])
    API->>TTS: Generate spoken follow-up in detected_language
    TTS-->>API: Audio stream / base64 + response text
    API-->>UI: Updated live form card + spoken question ("Ward 14 note ho gaya. Kripya landmark batayein.")
    C->>UI: Speaks landmark ("Gandhi Nagar school ke paas")
    UI->>API: Audio blob + session_id
    API->>DB: Save ticket JV-2026-XXXX + cluster check
    API-->>UI: Spoken confirmation + Tracking ID + PDF Download button
```

---

## Full Tech Stack & Tools

| Layer | Technology / Tool | Role & Rationale |
| :--- | :--- | :--- |
| **Backend Framework** | **Python 3.15 + FastAPI + Uvicorn** | Async performance, auto OpenAPI docs (`/docs`), native Python AI SDK support, runs natively on this machine. |
| **Package Manager** | **`uv`** | Ultra-fast virtual environment & dependency installation (`/Users/revanth/.local/bin/uv`). |
| **Database** | **SQLite (`aiosqlite` / `sqlite3`)** | Zero-config ACID persistence for tickets, conversation sessions, ward clusters, and officer notes. |
| **Frontend UI** | **HTML5 + Tailwind CSS (CDN/local) + Vanilla ES6 Modules** | Instant zero-build load, mobile-first Citizen mode + Desktop Officer Dashboard, clean Web Audio API integration. |
| **Audio Capture** | **Browser `MediaRecorder` API + Web Audio Analyser** | Live animated mic waveform, silence/pause detection, records clean audio blobs for backend models. |
| **PDF Generation** | **`reportlab` (or `fpdf2`)** | Generates crisp downloadable official grievance/RTI PDF letters with tracking QR/ID. |
| **Testing & QA** | **`pytest` + `httpx` (`TestClient`)** | Fast automated API, slot-filling, clustering, and database verification. |

---

## Exact AI & Voice Models Matrix

| Function | Primary Model | Secondary / Alternative | Zero-Key Fallback | Why This Choice |
| :--- | :--- | :--- | :--- | :--- |
| **Speech-to-Text (STT)** | **Google `gemini-3.8-flash`** *(Multimodal Audio Input)* | **Sarvam AI `saaras:v4`** *(22 Indian languages + code-mix)* OR **Groq `whisper-large-v3-turbo`** | **Browser `SpeechRecognition` API** | `gemini-3.8-flash` handles audio + JSON extraction in one call; `saaras:v4` excels at heavy Hinglish/Tanglish & noisy audio. |
| **Hands-Free Dictation & MCP** | **Wispr Flow App** *(Desktop/Mobile Hotkey)* | **Wispr Flow MCP** (`https://api.wisprflow.ai/connect/mcp`) | **Wispr Adapter** (`wispr_adapter.py` ready for `platform-api.wisprflow.ai`) | Delivers instant cleaned dictation for demo/officers without waiting on gated REST API approval. |
| **Civic Reasoning, Routing & Translation (LLM)** | **Google `gemini-3.8-flash`** *(Structured JSON mode)* | **Groq Llama 3.3 70B** *(Optional text fallback)* | **Deterministic Keyword & Slot Engine** | Sub-second structured extraction, self-correction resolution, urgency scoring, and officer translation. |
| **Text-to-Speech (TTS)** | **Sarvam AI `bulbul:v4-flash`** *(Model ID: `bulbul:v4-flash`)* | **`edge-tts`** *(Free high-quality neural voices for hi-IN, ta-IN, te-IN, en-IN)* | **Browser `window.speechSynthesis`** | `bulbul:v4-flash` gives sub-250ms authentic Indian voices; `edge-tts` works free with zero API key! |

> [!TIP]
> Using **`edge-tts`** alongside **`bulbul:v4-flash`** ensures natural neural Indian voices (`hi-IN-SwaraNeural`, `ta-IN-PallaviNeural`, `te-IN-ShrutiNeural`, `en-IN-NeerjaNeural`) even if a user only provides a single `GEMINI_API_KEY`!

---

## Full Application Structure & Data Model

### 1. Database Schema (`SQLite`)
- **`tickets`**: `id`, `tracking_id` (`JV-2026-XXXX`), `citizen_name`, `phone`, `original_transcript`, `cleaned_transcript`, `english_translation`, `detected_language`, `department`, `category`, `ward`, `landmark`, `urgency` (`CRITICAL` / `HIGH` / `MEDIUM` / `LOW`), `status` (`SUBMITTED` / `ASSIGNED` / `IN_PROGRESS` / `RESOLVED`), `cluster_key`, `assigned_officer`, `officer_notes`, `created_at`, `updated_at`
- **`sessions`**: `session_id`, `intent` (`grievance` / `status_check` / `scheme_match`), `current_slots_json`, `missing_slots_json`, `conversation_history_json`, `language`, `updated_at`
- **`schemes`**: `id`, `name`, `ministry`, `category`, `eligibility_rules_json`, `benefit_summary`, `required_documents_json`, `state_scope`
- **`officer_briefings`**: `id`, `source` (`wispr_mcp` / `manual`), `ward`, `title`, `summary`, `created_at`

### 2. Core API Endpoints
- `GET /api/health` — Reports active AI/voice providers (`gemini`, `sarvam`, `groq`, `edge_tts`, `wispr_mcp`).
- `POST /api/voice/interact` — Accepts `multipart/form-data` audio (`webm`/`wav`) + `session_id` + `mode`; runs STT → Civic Brain → TTS and returns `{ cleaned_text, raw_note, intent, slots, missing_slots, reply_text, reply_audio_base64, ticket, matched_schemes }`.
- `POST /api/text/interact` — Accepts JSON `{ text, session_id, source: "wispr_flow" | "typed" }`; powers both **Wispr Flow Dictation Mode** and instant text testing.
- `GET /api/tickets/{tracking_id}` — Lookup ticket status (also triggered by voice).
- `GET /api/tickets/{tracking_id}/pdf` — Downloads formal bilingual official complaint letter PDF.
- `GET /api/officer/tickets` — Lists all tickets with filter by `department`, `urgency`, `status`, plus computed **Ward Cluster Alerts**.
- `PATCH /api/officer/tickets/{tracking_id}` — Updates status (`ASSIGNED`, `IN_PROGRESS`, `RESOLVED`) & officer notes.
- `GET /api/schemes` & `POST /api/schemes/match` — Searches and matches Indian welfare schemes.
- `POST /api/officer/wispr-sync` — Imports/stores field officer inspection notes (from Wispr MCP payload or pasted Wispr transcript) and links matching ward tickets.

---

## Proposed Changes

All application files will be created cleanly inside `/Users/revanth/civic service project`:

### Core Configuration & Dependencies
#### [NEW] pyproject.toml
Defines Python 3.12+ / 3.15 dependencies (`fastapi`, `uvicorn[standard]`, `python-multipart`, `pydantic`, `pydantic-settings`, `google-genai`, `httpx`, `groq`, `fpdf2`, `edge-tts`, `pytest`).

#### [NEW] .env.example
Documents optional and recommended keys: `GEMINI_API_KEY`, `SARVAM_API_KEY`, `GROQ_API_KEY`, `WISPR_API_KEY`, `WISPR_MCP_URL=https://api.wisprflow.ai/connect/mcp`.

#### [NEW] app/config.py
Loads settings cleanly via `pydantic-settings` and exposes active provider capability flags.

---

### Database & Civic Knowledge Base
#### [NEW] app/database.py
Initializes SQLite tables (`tickets`, `sessions`, `schemes`, `officer_briefings`), generates `JV-2026-XXXX` IDs, computes ward+category cluster counts, and seeds realistic demo civic tickets & 12+ real Indian welfare schemes (PM-KISAN, Ayushman Bharat, PM Awas, Ujjwala, Old Age Pension, Ration/NFSA, Mudra Loan, etc.) so the Officer Dashboard looks rich immediately.

#### [NEW] app/models.py
Pydantic schemas for voice interaction responses, civic ticket slots, scheme matches, and officer updates.

---

### AI & Voice Pipeline Services
#### [NEW] app/services/stt_service.py
Unified Speech-to-Text router with Indian civic custom terms (`CPGRAMS`, `Aadhaar`, `Ration Card`, `Panchayat`, `Ward`, `BESCOM`, `BBMP`):
- Uses **Sarvam AI `saaras:v4`** when `SARVAM_API_KEY` is present.
- Uses **Groq `whisper-large-v3-turbo`** when `GROQ_API_KEY` is present.
- Delegates directly to **Gemini `gemini-3.8-flash` multimodal audio** when `GEMINI_API_KEY` is present.
- Includes optional **Wispr Voice Interface API** client hook (`wispr_adapter.py`) if a partner key is configured.

#### [NEW] app/services/civic_brain.py
Core intelligence powered by **`gemini-3.8-flash`** (with deterministic offline fallback):
- Processes either audio or text (including **Wispr Flow Dictation** text).
- Resolves self-corrections (*"Ward 12 nahi Ward 14"* → `Ward 14`), removes fillers, identifies intent (`grievance`, `status_check`, `scheme_match`), fills structured slots, detects missing fields, scores urgency, translates to clean English for officers, and writes empathetic replies in the citizen's language.

#### [NEW] app/services/tts_service.py
Text-to-Speech router returning base64 MP3/WAV audio:
- **Sarvam `bulbul:v4-flash`** (if `SARVAM_API_KEY` set) → **`edge-tts`** (free neural Indian voices in `hi-IN`, `ta-IN`, `te-IN`, `kn-IN`, `en-IN`) → graceful `null` fallback triggering Browser `speechSynthesis`.

#### [NEW] app/services/pdf_service.py
Generates clean, structured, downloadable PDF grievance letters using `fpdf2` containing Tracking ID, date, department, English formal petition, and original citizen statement.

---

### Backend API & Entrypoint
#### [NEW] app/main.py
FastAPI application mounting static assets and exposing all citizen, voice, scheme, PDF, and officer API routes.

---

### Frontend UI (Citizen Portal + Officer Dashboard)
#### [NEW] static/index.html
Responsive dual-view interface with a sleek switcher:
- **Citizen Voice Portal:** Language selector (Auto / Hindi / Tamil / Telugu / Kannada / English), giant animated **Tap-to-Speak** mic button with live waveform, **"Wispr Flow Dictation"** quick-bar (auto-submits on pause), live auto-filling Civic Ticket Card, spoken reply playback, PDF receipt download, and Voice Scheme Matcher tab.
- **Officer Triage Dashboard:** KPI summary cards, Ward Cluster Alerts banner, filterable bilingual ticket table (Original Regional + English translation + Urgency pill + 1-click status switcher), and **Wispr MCP Field Briefing** panel.

#### [NEW] static/app.js
Manages `MediaRecorder`, Web Audio waveform canvas, browser `SpeechRecognition`/`speechSynthesis` fallbacks, Wispr Flow auto-submit pause timer, live form slot animations, and Officer Dashboard state updates.

#### [NEW] static/styles.css
Custom glassmorphic pulse animations, accessible high-contrast typography, and mobile-friendly touch targets.

---

### Automated Tests
#### [NEW] tests/test_api.py
Automated test suite covering health checks, offline/fallback civic slot-filling, self-correction handling, ticket creation, ward cluster detection, status tracking, scheme eligibility matching, PDF export (`application/pdf`), and officer status updates.

---

## Verification Plan

### Automated Tests
After building the application, run:
```bash
uv run pytest -v
```
This will verify:
1. Database initialization, seeded schemes/tickets, and `JV-2026-XXXX` ID generation.
2. Text & Wispr-dictation intake (`/api/text/interact`) for multi-turn slot filling and self-correction handling.
3. Voice upload endpoint (`/api/voice/interact`) validation and fallback routing.
4. Ward cluster detection and officer status update closed-loop (`/api/officer/tickets`).
5. Welfare scheme matching (`/api/schemes/match`) and formal PDF generation (`GET /api/tickets/{id}/pdf` returns HTTP 200 with PDF header).

### Manual Verification
1. Start the server locally (`uv run uvicorn app.main:app --reload`) and open `http://127.0.0.1:8000` in Chrome.
2. **Citizen Voice Flow:** Tap the Mic button, speak a complaint in Hindi/Hinglish/English with a deliberate correction (*"Ward 12, sorry Ward 14"*), verify live form fields populate, answer the spoken follow-up question, confirm spoken Tracking ID playback, and download the generated PDF.
3. **Wispr Flow Dictation Mode:** Place cursor in the **Wispr Flow Dictation Bar**, trigger the Wispr Flow desktop hotkey, dictate a complaint or status query, and verify automatic submission and TTS response.
4. **Officer Closed-Loop Check:** Switch to the **Officer Dashboard** tab, confirm the bilingual complaint and ward cluster alert appear, update status to `ASSIGNED`, then ask for the ticket status by voice on the Citizen tab to verify the updated spoken response.
