"""Generate a clean, 100% text-selectable Round 2 Pitch Deck PDF (<=30 pages, <=10 MB)."""

from pathlib import Path
from fpdf import FPDF

OUT_PATH = Path(__file__).resolve().parent.parent / "pitch_deck.pdf"
FONT_PATH = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "NotoSans-Regular.ttf"

SLIDES = [
    (
        "JanVaani: Voice-First Civic & Welfare OS for Bharat",
        [
            "Theme: Public Infrastructure and Civic Services (Scaler x Wispr Build Out Loud 2026)",
            "Tagline: Zero Forms. Zero Typing. Speak Your Language, Get Public Services Done.",
            "Core Promise: A closed-loop, multilingual Voice OS that turns natural speech (and 2G missed calls) into accountable government action—preventing middleman extortion and premature paper closures.",
        ],
    ),
    (
        "1. The Problem: Why Citizens Are Locked Out Today",
        [
            "- Paper Closures & Low Trust: DARPG CPGRAMS receives 24+ lakh grievances/year, yet citizen satisfaction is only 44%-54%, driving >2.53 lakh appeals from premature closures and 1.6-1.85 lakh pending state backlogs.",
            "- Digital & Literacy Divide: ~38% of India (~579M people) is offline; 220M-350M use 2G feature phones; formal digital literacy is 24.7% (18.1% rural); only 9.4% of senior citizens (60+) are online.",
            "- Middlemen ('Dalaals') & Bribes: 50%-56% of citizens report bribe exposure in local civic offices because they cannot verify official Rs 0 statutory fees or fill English-first forms.",
            "- Welfare Exclusion: Millions of MGNREGA/ration beneficiaries face silent deletions from Aadhaar-Job Card-NPCI ABPS 3-way mismatches and worn-fingerprint biometric failures.",
        ],
    ),
    (
        "2. Why Existing Solutions Fail",
        [
            "- CPGRAMS / Samadhan Didi: Simplifies filing, but allows unilateral officer closure—failing to stop 'paper closures'.",
            "- UMANG / myScheme: 100% pull-based with complex English/web forms; citizens must already know which scheme to search.",
            "- Haqdarshak / CSCs: Depend on physical agent availability and per-service fees.",
            "- Legacy IVR Bots: Break on regional micro-dialects, crash on Hinglish/Tanglish code-mixing, and fail 'Press 1' DTMF menus in noisy environments.",
        ],
    ),
    (
        "3. The JanVaani Solution (Closed-Loop Voice OS)",
        [
            "1. Speak Naturally (Zero Forms): 1-tap smartphone mic OR toll-free 2G missed-call callback in Hindi, Tamil, Telugu, Kannada, Hinglish, or English.",
            "2. Smart Self-Correction & Slot-Fill: Resolves mid-sentence edits ('Ward 12, nahi sorry Ward 14' -> Ward 14) and asks only for missing fields like landmark.",
            "3. Dalaal-Proof Fee Shield & Bilingual PDF: Speaks statutory fee (Rs 0) and SLA upfront, generates JV-2026-XXXX + formal bilingual petition PDF.",
            "4. Anti-Paper-Closure Verification Lock: Officers cannot unilaterally close tickets. Marking done sets PENDING_VERIFY until the citizen (or 3 ward neighbors) confirms by voice.",
        ],
    ),
    (
        "4. Top 10 Breakthrough Features",
        [
            "1. Anti-Paper-Closure Citizen & 3-Neighbor Verification Lock (max 2 reopens -> Nodal Escalation)",
            "2. Dialect & Code-Mix Self-Correction Engine with live Heard-vs-Cleaned diff",
            "3. Multimodal Photo & Hazard Triage with automatic EXIF GPS/PII scrubbing",
            "4. Zero-Data 2G Feature-Phone Missed-Call Voice Bridge + SMS tracking receipt",
            "5. Voice eKYC Medic (Aadhaar-ABPS-NPCI mismatch diagnostic + pre-filled PDF)",
            "6. Anti-Middleman Fee Shield + Ephemeral PII-free Anonymous Bribe Ping",
            "7. Proactive Life-Event Benefit Push (Estonia Once-Only style: turned 60 / crop loss)",
            "8. Wispr Flow Hands-Free Dictation Bar + Officer MCP Field Briefing Sync",
            "9. Geo-Ward Duplicate Cluster Detection & Live SLA Escalation Radar",
            "10. Conversational Slot-Filling + Spoken Bilingual Official Petition PDF",
        ],
    ),
    (
        "5. Addressable Market (India TAM / SAM / SOM)",
        [
            "- TAM (Total Addressable Market): 1.4B+ citizens interacting with public infrastructure, PDS, pensions, and welfare — including 579M offline citizens, 220M-350M feature-phone users, and 740M+ smartphone users.",
            "- SAM (Serviceable Addressable Market): 24+ lakh annual central CPGRAMS grievances + 10M+ state/municipal/panchayat complaints + 300M+ rural/semi-urban welfare beneficiaries across 250,000+ Gram Panchayats and 4,800+ Urban Local Bodies (ULBs).",
            "- SOM (Serviceable Obtainable Market - Year 1): 50 municipal wards & 5 district block administrations (~2M citizens, 150k+ annual voice-resolved tickets & scheme packets).",
        ],
    ),
    (
        "6. Architecture & 10k-100k Concurrent Scale Design",
        [
            "- Prototype Stack: Python 3.15 + FastAPI + Uvicorn + SQLite + Tailwind/Web Audio UI + fpdf2/uharfbuzz/Noto Indic fonts, packaged via Docker Compose (boots with zero secret keys).",
            "- 100k Concurrent Production Design: Cloudflare Anycast + Envoy L7 Sticky WebSockets + Exotel/FreeSWITCH SIP Gateway -> Stateless FastAPI pods -> Redis Semantic Cache (35% cache hit cuts p50 <= 850ms) -> Kafka async workers (PDF, ward geo-clustering, SLA timers) -> Sharded PostgreSQL + PgBouncer + Read Replicas.",
            "- Resilience: 3-state Circuit Breakers across AI/Voice providers + bounded Redis admission queues + graceful downgrade to browser Web Speech.",
        ],
    ),
    (
        "7. Third-Party Dependencies, Costs & Availability Risks",
        [
            "- Google Gemini (gemini-3.8-flash / 3.8-live): Multimodal audio STT + structured JSON Civic Brain. Risk: Tier-1 RPM/TPM caps at burst. Mitigation: Redis semantic cache + Vertex AI Provisioned Throughput + Groq/Sarvam/Deterministic failover.",
            "- Sarvam AI (saaras:v4 STT, bulbul:v4-flash TTS): Best-in-class 22 Indian languages + code-mix (~Rs 0.49/min STT, <250ms TTFA TTS). Risk: Public API quota under 100k load. Mitigation: Dedicated Enterprise capacity + Gemini/Groq failover.",
            "- Groq (whisper-large-v3-turbo, $0.04/hr): High-speed burst STT fallback. Risk: 400k ASH/hr dev cap. Mitigation: Secondary fallback behind Sarvam/Gemini.",
            "- Wispr Flow (Desktop Dictation + Read-Only MCP api.wisprflow.ai/connect/mcp): Backend REST API is gated/approval-only. Mitigation: We use Wispr Dictation Bar + MCP for officer field briefings without depending on gated REST keys.",
            "- edge-tts: Used for local/MVP neural fallback ONLY (throttles under concurrency -> replaced by Sarvam bulbul:v4-flash or Azure Speech in prod).",
        ],
    ),
    (
        "8. Go-To-Market & Launch Plan",
        [
            "- Phase 1 (Months 1-2 - Campus & Ward Pilot): Deploy with 1-2 Urban Local Bodies (ULBs) & Common Service Centres (CSCs) as a zero-cost voice intake kiosk & WhatsApp/web link.",
            "- Phase 2 (Months 3-5 - 2G Toll-Free Bridge): Partner with Exotel/Knowlarity for toll-free missed-call callbacks targeting rural panchayats, elderly pensions, and MGNREGA eKYC camps.",
            "- Phase 3 (Months 6-12 - DPI & State Integration): Connect Bhashini open APIs, CPGRAMS/State CM Helpline webhooks, and consent-based DigiLocker life-event triggers for proactive welfare delivery.",
            "- Revenue / Sustainability: B2G SaaS licensing per Municipality/District (Rs 2-5L/year) + CSR/Philanthropy grants for rural 2G voice access — always Rs 0 free for citizens.",
        ],
    ),
    (
        "9. Measurable Impact & Hackathon Readiness",
        [
            "- True Resolution Rate: Target >85% citizen-verified resolution vs 44%-54% national baseline.",
            "- Speed & Savings: <60s voice intake, zero middleman fees, duplicate ward cluster compression.",
            "- Working Round 2 Prototype: Public GitHub repo, Docker Compose zero-key startup, 18+ passing integration tests, bilingual Indic PDF export, and live Citizen -> Officer -> Citizen closed-loop demo.",
        ],
    ),
]


def build_deck(output_path: Path = OUT_PATH) -> Path:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    has_noto = FONT_PATH.exists() and FONT_PATH.stat().st_size > 10_000
    if has_noto:
        pdf.add_font("NotoSans", "", str(FONT_PATH))

    def _safe(txt: str) -> str:
        return txt if has_noto else txt.replace("—", "-").replace("–", "-")

    for idx, (title, bullets) in enumerate(SLIDES, start=1):
        pdf.add_page()
        # Header bar
        pdf.set_fill_color(15, 23, 42)
        pdf.rect(0, 0, 210, 26, style="F")
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("NotoSans" if has_noto else "Helvetica", "" if has_noto else "B", 15)
        pdf.set_xy(14, 8)
        pdf.cell(0, 10, _safe(title), new_x="LMARGIN", new_y="NEXT")

        # Body bullets
        pdf.set_text_color(30, 41, 59)
        pdf.set_xy(14, 34)
        pdf.set_font("NotoSans" if has_noto else "Helvetica", "", 11)
        for bullet in bullets:
            pdf.multi_cell(182, 7, _safe(bullet), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(3)

        # Footer
        pdf.set_y(-18)
        pdf.set_font("NotoSans" if has_noto else "Helvetica", "" if has_noto else "I", 9)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(0, 8, f"JanVaani | Scaler x Wispr Build Out Loud 2026 | Slide {idx} of {len(SLIDES)}", align="C")

    pdf.output(str(output_path))
    return output_path


if __name__ == "__main__":
    out = build_deck()
    print(f"Generated {out} ({out.stat().st_size} bytes, {len(SLIDES)} slides)")
