"""Civic Brain: self-correction, slot-filling, multimodal EXIF-safe triage, and routing."""

import asyncio
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import re
import uuid

from PIL import Image

from app.config import Settings, get_settings
from app.database import (
    compute_cluster_key,
    generate_tracking_id,
    get_connection,
    hash_phone,
    refresh_cluster_counts,
    sla_hours_for_urgency,
    utc_now_iso,
)
from app.models import (
    CivicSlots,
    SchemeOut,
    SelfCorrection,
    TicketOut,
    VoiceInteractResponse,
)
from app.services.circuit_breaker import circuit_breaker
from app.services.language_pipelines import (
    LANGUAGE_PIPELINES,
    get_language_pipeline,
)
from app.services.tts_service import synthesize_speech
from app.services.user_db import upsert_user_ticket


GREETINGS_BY_LANG = {code: pipe.get_greeting() for code, pipe in LANGUAGE_PIPELINES.items()}


def _localized_followup(lang: str, missing: list[str], ward: str | None, dept: str | None) -> str:
    pipe = get_language_pipeline(lang)
    both = "ward" in missing and "landmark" in missing
    only_ward = "ward" in missing and "landmark" not in missing
    if both:
        return pipe.get_address_and_phone_prompt(ward, dept)
    if only_ward:
        return pipe.get_ward_and_phone_prompt()
    return pipe.get_landmark_prompt(ward, dept)


def _localized_confirmation(lang: str, tid: str, dept: str, sla_h: int, cluster_cnt: int, ward: str, district: str = "Coimbatore") -> str:
    pipe = get_language_pipeline(lang)
    return pipe.get_ticket_confirmation(
        tracking_id=tid,
        dept=dept,
        sla_hours=sla_h,
        cluster_cnt=cluster_cnt,
        ward=ward,
        district=district,
    )


def _localized_problem_prompt(lang: str) -> str:
    return get_language_pipeline(lang).get_problem_prompt()


def _localized_when_prompt(lang: str, dept: str | None, cat: str | None) -> str:
    return get_language_pipeline(lang).get_when_prompt(dept, cat)


def _localized_evidence_prompt(lang: str, dept: str | None, ward: str | None) -> str:
    return get_language_pipeline(lang).get_evidence_prompt(dept, ward)


def analyze_evidence_file(file_bytes: bytes, filename: str = "evidence.jpg") -> tuple[str | None, str]:
    """Scrub EXIF PII if image, support video/document proof, record timestamp, and return (saved_path, analysis_summary)."""
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    ext = Path(filename).suffix.lower()
    if ext in (".mp4", ".mov", ".webm", ".avi", ".mkv"):
        target_dir = Path("./data/uploads")
        target_dir.mkdir(parents=True, exist_ok=True)
        out_path = target_dir / f"video_{uuid.uuid4().hex[:10]}{ext}"
        out_path.write_bytes(file_bytes)
        return str(out_path), f"Video proof ({len(file_bytes)//1024} KB) verified & logged at {ts}"
    saved = scrub_image_exif(file_bytes)
    if saved:
        try:
            with Image.open(saved) as img:
                w, h = img.size
            return saved, f"Image verified ({w}x{h}px) | EXIF GPS/PII scrubbed | Logged at {ts}"
        except Exception:
            return saved, f"Image evidence logged | EXIF scrubbed | {ts}"
    # Non-image document/file support
    if file_bytes:
        target_dir = Path("./data/uploads")
        target_dir.mkdir(parents=True, exist_ok=True)
        safe_name = f"doc_{uuid.uuid4().hex[:10]}_{Path(filename).name[:30]}"
        out_path = target_dir / safe_name
        out_path.write_bytes(file_bytes)
        return str(out_path), f"Document evidence ({len(file_bytes)} bytes) logged at {ts}"
    return None, f"No attachment | Logged at {ts}"


def resolve_self_corrections(raw_text: str) -> tuple[str, list[SelfCorrection]]:
    """
    Detect and resolve mid-sentence spoken corrections and remove common speech fillers.
    Example: 'Ward 12, nahi sorry Ward 14' -> ('Ward 14', [SelfCorrection('Ward 12', 'Ward 14')])
    """
    text = (raw_text or "").strip()
    corrections: list[SelfCorrection] = []

    # Pattern 1: "Ward 12, nahi sorry Ward 14" / "Ward 12 actually Ward 14"
    ward_corr_pattern = re.compile(
        r"\b(Ward\s*\d+)\b\s*[,.\-—]*\s*(?:nahi\s+sorry|sorry|nahi|actually|matlab|no)\s+\b(Ward\s*\d+)\b",
        re.IGNORECASE,
    )
    for match in ward_corr_pattern.finditer(text):
        orig = re.sub(r"\s+", " ", match.group(1)).title()
        corr = re.sub(r"\s+", " ", match.group(2)).title()
        corrections.append(SelfCorrection(original=orig, corrected=corr))
    text = ward_corr_pattern.sub(lambda m: re.sub(r"\s+", " ", m.group(2)).title(), text)

    # Pattern 2: generic "X nahi sorry Y" / "X actually Y" for single words/numbers
    generic_pattern = re.compile(
        r"\b(\w+)\b\s*[,.\-—]*\s*(?:nahi\s+sorry|actually|matlab)\s+\b(\w+)\b",
        re.IGNORECASE,
    )
    for match in generic_pattern.finditer(text):
        orig, corr = match.group(1), match.group(2)
        if orig.lower() != corr.lower():
            corrections.append(SelfCorrection(original=orig, corrected=corr))
    text = generic_pattern.sub(lambda m: m.group(2), text)

    # Strip common hesitation fillers
    text = re.sub(r"\b(umm+|uhh+|arre\s+bhaiya|arre|basically|like)\b", "", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s{2,}", " ", text).strip(" ,.")
    return cleaned or raw_text.strip(), corrections


def detect_language(text: str, hint: str = "auto") -> str:
    """Lightweight language detector across Devanagari, Tamil, Telugu, Kannada, Hinglish, and English."""
    if hint and hint != "auto":
        return hint[:2].lower()
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    if re.search(r"[\u0B80-\u0BFF]", text):
        return "ta"
    if re.search(r"[\u0C00-\u0C7F]", text):
        return "te"
    if re.search(r"[\u0C80-\u0CFF]", text):
        return "kn"
    hinglish_markers = ("paani", "nahi", "mein", "hai", "kya", "mera", "meri", "ke paas", "bijli", "kachra", "kisan", "paisa")
    low = text.lower()
    if any(w in low for w in hinglish_markers):
        return "hi"
    if any(w in low for w in ("pakkam", "velai", "thanni", "vanakkam")):
        return "ta"
    if any(w in low for w in ("vastunnayi", "neellu", "panchayati")):
        return "te"
    return "en"


def scrub_image_exif(photo_bytes: bytes, upload_dir: Path | None = None) -> str | None:
    """
    Re-encode image without EXIF GPS/device PII metadata and save sanitized JPEG.
    Returns saved relative path or None if invalid image.
    """
    if not photo_bytes:
        return None
    try:
        with Image.open(io.BytesIO(photo_bytes)) as img:
            rgb = img.convert("RGB")
            target_dir = upload_dir or Path("./data/uploads")
            target_dir.mkdir(parents=True, exist_ok=True)
            filename = f"evidence_{uuid.uuid4().hex[:12]}.jpg"
            out_path = target_dir / filename
            # Saving fresh RGB pixels without exif= strips all EXIF/GPS tags
            rgb.save(out_path, format="JPEG", quality=85)
            return str(out_path)
    except Exception:
        return None


def photo_hint_only(text: str) -> bool:
    low = text.strip().lower()
    return low in ("skip", "skip evidence", "no photo", "uploaded photo evidence")


def _deterministic_extract(cleaned_text: str, existing: CivicSlots) -> tuple[str, CivicSlots, str]:
    """Zero-key deterministic intent, slot, urgency, and English summary extractor."""
    low = cleaned_text.lower()
    slots = existing.model_copy()

    # Tracking ID lookup
    tid_match = re.search(r"\b(JV-\d{4}-\d{3,6})\b", cleaned_text, re.IGNORECASE)
    if tid_match:
        slots.tracking_id = tid_match.group(1).upper()

    # Phone number extraction (10-digit Indian mobile numbers or +91/0 prefixed)
    phone_match = re.search(r"\b(?:(?:\+?91|0)?[-\s]?)?([6-9]\d{9})\b", cleaned_text)
    if phone_match:
        slots.phone = phone_match.group(1)

    # Intent detection
    if any(k in low for k in ("ekyc", "e-kyc", "abps", "npci", "fingerprint", "aadhaar", "job card", "seeding")):
        intent = "ekyc_medic"
    elif any(k in low for k in ("bribe", "rishwat", "paise maange", "dalaal", "commission", "agent demanded")):
        intent = "bribe_report"
    elif any(k in low for k in ("status", "kya hua", "track", "kab tak")) or (
        slots.tracking_id and not any(k in low for k in ("paani", "water", "light", "kachra", "transformer"))
    ):
        intent = "status_check"
    elif any(k in low for k in ("scheme", "yojana", "kisan", "pension", "ration", "ayushman", "eligible", "milegi")):
        intent = "scheme_match"
    else:
        intent = "grievance"

    # District extraction (strictly matches spoken district if stated)
    for d_name in ("Coimbatore", "Chennai", "Madurai", "Bengaluru", "Bangalore", "Delhi"):
        if re.search(rf"\b{d_name}\b", cleaned_text, re.IGNORECASE):
            slots.district = "Bengaluru" if d_name.lower() == "bangalore" else d_name
            break

    # Ward extraction (supports English, Tamil 'ward எண் 33', Hindi, Telugu, Kannada)
    ward_match = re.search(
        r"\b(?:ward|வார்டு|வार्ड|వార్డు|ವಾರ್ಡ್)\s*(?:number|no\.?|எண்|संख्या|నంబర్)?\s*(\d+)\b",
        cleaned_text,
        re.IGNORECASE,
    )
    if ward_match:
        slots.ward = f"Ward {ward_match.group(1)}"

    # Landmark extraction (supports English, Hinglish, Tamil 'அருகில்/பக்கம்', streets, roads)
    landmark_patterns = [
        r"(?:near|opposite|opp|behind|at|on|ke paas|ke samne|pakkam)\s+([A-Za-z0-9\s]{3,40})",
        r"([^\n,.]{3,40}?)\s+(?:அதன்\s+அருகில்|அருகில்|பக்கம்|దగ్గర|ಹತ್ತಿರ|ಬಳಿ|ke paas|ke samne)",
        r"([A-Za-z0-9\s]{3,35})\s+(?:school|hospital|temple|mandir|stand|tank|market|campus|college|road|street|salai|cross|circle|colony|nagar)",
    ]
    if not slots.landmark:
        for pat in landmark_patterns:
            m = re.search(pat, cleaned_text, re.IGNORECASE)
            if m:
                is_suffix = any(k in pat for k in ("school", "hospital", "temple", "mandir", "stand", "tank", "market", "campus", "college", "road", "street", "salai", "cross", "circle", "colony", "nagar"))
                candidate = m.group(0 if is_suffix else 1).strip(" ,.")
                candidate = re.sub(r"\b(?:ward|வார்டு|வार्ड|వార్డు|ವಾರ್ಡ್)\s*\d+\b", "", candidate, flags=re.IGNORECASE).strip(" ,.")
                if len(candidate) >= 3:
                    candidate = re.sub(r"\b(?:(?:\+?91|0)?[-\s]?)?[6-9]\d{9}\b", "", candidate).strip(" ,.")
                    candidate = re.sub(r"\b(causing|leading|with|and)\b.*$", "", candidate, flags=re.IGNORECASE).strip(" ,.")
                    if len(candidate) >= 3:
                        slots.landmark = candidate.title()
                        break
        # If user replied specifically with a short location phrase during follow-up
        if not slots.landmark and existing.ward and existing.department and len(cleaned_text.split()) <= 8:
            candidate = re.sub(r"\b(?:(?:\+?91|0)?[-\s]?)?[6-9]\d{9}\b", "", cleaned_text).strip(" ,.")
            if len(candidate) >= 3 and not any(k in candidate.lower() for k in ("paani", "water", "light", "pipe", "wire", "spark", "kachra", "garbage", "status", "scheme", "din", "days")):
                slots.landmark = candidate.title()

    # Department & Category routing (Multi-lingual support: EN, HI, TA, TE, KN)
    if any(k in low for k in ("paani", "water", "pipe", "tanki", "drain", "sewer", "nala", "thanni", "குடிநீ", "தண்ணீ", "சாக்கடை", "నీరు", "నీటి", "త్రాగునీ", "మురుగునీ", "ನೀರು", "ನೀರಿನ", "ಕುಡಿಯುವ ನೀರಿನ", "ಚರಂಡಿ", "ಪೈಪ್", "पानी", "नाली")):
        slots.department = "Water Board"
        slots.category = "Pipeline Burst" if any(k in low for k in ("pipe", "phat", "toot", "leak", "ஒடை", "உடை", "పగిలి", "ಒಡೆ", "ಪೈಪ್")) else "Water Supply"
    elif any(k in low for k in ("transformer", "spark", "current", "wire", "bijli", "electricity", "light", "pole", "khamba", "மின்சார", "மின்மாற்றி", "தெரு விளக்", "மின் கம்ப", "విద్యుత్", "వీధి దీప", "వీధి దీపాలు", "దీపాలు", "ట్రాన్స్", "ವಿದ್ಯುತ್", "ಬೀದಿ ದೀಪ", "ಟ್ರಾನ್ಸ್", "बिजली", "लाइट", "ट्रांसफॉर्मर")):
        slots.department = "Electricity Board"
        slots.category = "Transformer Hazard" if any(k in low for k in ("spark", "wire", "current", "khamba", "கம்பி", "தீப்பொறி")) else "Streetlight Outage"
    elif any(k in low for k in ("kachra", "garbage", "waste", "safai", "toilet", "sanitation", "குப்பை", "தூய்மை", "చెత్త", "పారిశుధ్యం", "ಕಸ", "ನೈರ್ಮಲ್ಯ")):
        slots.department = "Municipal Sanitation"
        slots.category = "Waste Collection"
    elif any(k in low for k in ("road", "pothole", "gaddha", "sadak", "சாலை", "குழி", "ரோடு", "రోడ్డు", "గుంతలు", "ರಸ್ತೆ", "ಗುಂಡಿ")):
        slots.department = "Public Works (Roads)"
        slots.category = "Road Damage"
    elif any(k in low for k in ("ration", "pds", "dealer", "grain", "ரேஷன்", "ரேசன்", "రేషన్", "ರೇಷನ್")):
        slots.department = "Food & Civil Supplies"
        slots.category = "Ration / PDS"
    elif not slots.department:
        # Only assign Municipal General if the user actually described a non-greeting problem
        greetings = {"hi", "hello", "hey", "vanakkam", "namaste", "namaskaram", "ok", "yes", "no", "வணக்கம்", "நமஸ்காரம்", "నమస్కారం", "ನಮಸ್ಕಾರ"}
        if len(cleaned_text.split()) >= 3 and low.strip(" .!?") not in greetings:
            slots.department = "Municipal General"
            slots.category = "Civic Grievance"

    # Urgency scoring
    if any(k in low for k in ("spark", "live wire", "current", "shock", "4 din", "4 days", "burst", "phat", "flood", "emergency")):
        slots.urgency = "CRITICAL"
    elif any(k in low for k in ("outage", "nahi aa raha", "broken", "band hai", "5 din")):
        slots.urgency = "HIGH"
    elif not existing.urgency:
        slots.urgency = "MEDIUM"

    if not slots.summary:
        slots.summary = cleaned_text[:180]

    # When did it occur extraction (supports English, Tamil, Hindi, Telugu, Kannada)
    when_match = re.search(
        r"\b(\d+\s*(?:days?|hours?|hrs?|weeks?|din|ghante|hafte|நாட்கள்|நாட்களாக|நாள்|மணி|రోజులు|ದಿನ)|yesterday|today|this morning|last night|kal|aaj|subah|நேற்று|இன்று|காగా|నిన్న|ఈరోజు)\b",
        cleaned_text,
        re.IGNORECASE,
    )
    if when_match:
        slots.when_occurred = when_match.group(0).strip()
    elif existing.department and not existing.when_occurred and not photo_hint_only(cleaned_text):
        # If responding specifically to the "how many days / details" prompt
        if len(cleaned_text.split()) <= 20 and not re.search(r"\b(?:ward|வார்டு)\s*\d+\b", cleaned_text, re.IGNORECASE):
            slots.when_occurred = cleaned_text[:120]

    eng_translation = f"{slots.category} in {slots.ward or 'unspecified ward'}"
    if slots.landmark:
        eng_translation += f" near {slots.landmark}"
    eng_translation += f" — {cleaned_text}"
    return intent, slots, eng_translation


async def _gemini_extract(
    cleaned_text: str,
    existing: CivicSlots,
    photo_bytes: bytes | None,
    api_key: str,
) -> tuple[str, CivicSlots, str, str] | None:
    """Use Gemini 3.8 Flash (thinking=LOW for text, MEDIUM with photo) for structured extraction."""
    if not api_key or not circuit_breaker.allow_request("gemini_llm"):
        return None
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        prompt = (
            "You are JanVaani Civic AI for India. Extract structured JSON from the citizen's input.\n"
            f"Existing slots: {existing.model_dump_json()}\n"
            f"Citizen message: {cleaned_text}\n"
            "Return ONLY valid JSON with keys: intent (grievance|status_check|scheme_match|ekyc_medic|bribe_report), "
            "ward (e.g. 'Ward 14' or null), landmark (string or null), phone (10-digit mobile number or null), when_occurred (string or null), "
            "department (MUST be one of: 'Water Board', 'Electricity Board', 'Municipal Sanitation', 'Public Works (Roads)', 'Food & Civil Supplies', 'Municipal General'), "
            "category, urgency (CRITICAL for sparking transformer/live wire/3+ day water outage, else HIGH|MEDIUM|LOW), "
            "tracking_id (or null), english_translation, reply_in_citizen_language."
        )
        contents: list = [prompt]
        if photo_bytes:
            contents.append(types.Part.from_bytes(data=photo_bytes, mime_type="image/jpeg"))

        resp = await asyncio.wait_for(
            client.aio.models.generate_content(
                model="gemini-3.8-flash",
                contents=contents,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    thinking_config=types.ThinkingConfig(thinking_level="LOW"),
                ),
            ),
            timeout=6.0,
        )
        data = json.loads(resp.text or "{}")
        circuit_breaker.record_success("gemini_llm")

        merged = existing.model_copy()
        for fld in ("ward", "landmark", "phone", "when_occurred", "department", "category", "urgency", "tracking_id"):
            if data.get(fld):
                setattr(merged, fld, data[fld])
        merged.summary = merged.summary or cleaned_text[:180]
        return (
            data.get("intent", "grievance"),
            merged,
            data.get("english_translation", cleaned_text),
            data.get("reply_in_citizen_language", ""),
        )
    except Exception:
        circuit_breaker.record_failure("gemini_llm")
        return None


async def _groq_extract(
    cleaned_text: str,
    existing: CivicSlots,
    api_key: str,
) -> tuple[str, CivicSlots, str, str] | None:
    """Fast Groq LLM failover (openai/gpt-oss-120b) when Gemini is unavailable."""
    if not api_key or not circuit_breaker.allow_request("groq_llm"):
        return None
    try:
        from groq import AsyncGroq

        client = AsyncGroq(api_key=api_key)
        prompt = (
            "You are JanVaani Civic AI for India. Extract structured JSON from the citizen's input.\n"
            f"Existing slots: {existing.model_dump_json()}\n"
            f"Citizen message: {cleaned_text}\n"
            "Return ONLY valid JSON with keys: intent (grievance|status_check|scheme_match|ekyc_medic|bribe_report), "
            "ward (e.g. 'Ward 14' or null), landmark (string or null), phone (10-digit mobile number or null), when_occurred (string or null), "
            "department (MUST be one of: 'Water Board', 'Electricity Board', 'Municipal Sanitation', 'Public Works (Roads)', 'Food & Civil Supplies', 'Municipal General'), "
            "category, urgency (CRITICAL for sparking transformer/live wire/3+ day water outage, else HIGH|MEDIUM|LOW), "
            "tracking_id (or null), english_translation, reply_in_citizen_language."
        )
        resp = await asyncio.wait_for(
            client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                max_tokens=1200,
            ),
            timeout=8.0,
        )
        data = json.loads(resp.choices[0].message.content or "{}")
        circuit_breaker.record_success("groq_llm")

        merged = existing.model_copy()
        for fld in ("ward", "landmark", "phone", "when_occurred", "department", "category", "urgency", "tracking_id"):
            val = data.get(fld)
            if val is not None and str(val).strip():
                sval = str(val).strip()
                if fld == "ward" and sval.isdigit():
                    sval = f"Ward {sval}"
                setattr(merged, fld, sval)
        merged.summary = merged.summary or cleaned_text[:180]
        return (
            data.get("intent", "grievance"),
            merged,
            data.get("english_translation", cleaned_text),
            data.get("reply_in_citizen_language", ""),
        )
    except Exception:
        circuit_breaker.record_failure("groq_llm")
        return None


def _row_to_ticket(row) -> TicketOut:
    keys = set(row.keys())
    account_name = row["citizen_account_name"] if "citizen_account_name" in keys else None
    return TicketOut(
        id=row["id"],
        tracking_id=row["tracking_id"],
        citizen_name=row["citizen_name"] or account_name,
        original_transcript=row["original_transcript"],
        cleaned_transcript=row["cleaned_transcript"],
        self_corrections=[SelfCorrection(**c) for c in json.loads(row["self_corrections_json"] or "[]")],
        english_translation=row["english_translation"],
        detected_language=row["detected_language"],
        department=row["department"],
        category=row["category"],
        district=row["district"] if "district" in keys and row["district"] else "Coimbatore",
        ward=row["ward"],
        landmark=row["landmark"],
        urgency=row["urgency"],
        status=row["status"],
        reopen_count=row["reopen_count"],
        cluster_key=row["cluster_key"],
        cluster_count=row["cluster_count"],
        sla_deadline=row["sla_deadline"],
        citizen_id=row["citizen_id"] if "citizen_id" in keys else None,
        citizen_user_id=row["citizen_user_id"] if "citizen_user_id" in keys else None,
        citizen_phone=row["citizen_phone"] if "citizen_phone" in keys else None,
        citizen_email=row["citizen_email"] if "citizen_email" in keys else None,
        citizen_kyc_verified=(
            bool(row["citizen_kyc_verified"])
            if "citizen_kyc_verified" in keys and row["citizen_kyc_verified"] is not None
            else False
        ),
        citizen_district=row["citizen_district"] if "citizen_district" in keys else None,
        assigned_officer=row["assigned_officer"],
        officer_notes=row["officer_notes"],
        evidence_photo_path=row["evidence_photo_path"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


async def process_civic_turn(
    raw_text: str,
    session_id: str | None = None,
    language_hint: str = "auto",
    stt_provider: str = "typed",
    photo_bytes: bytes | None = None,
    photo_filename: str = "evidence.jpg",
    ephemeral_mode: bool = False,
    slow_tts: bool = False,
    guided_flow: bool = False,
    citizen_id: int | None = None,
    district: str | None = None,
    citizen_name: str | None = None,
    citizen_phone: str | None = None,
    settings: Settings | None = None,
    enable_tts: bool = True,
) -> VoiceInteractResponse:
    """Execute one full JanVaani turn: self-correction -> slot-fill -> DB/cluster -> TTS."""
    cfg = settings or get_settings()
    sid = session_id or f"sess_{uuid.uuid4().hex[:10]}"

    cleaned_text, corrections = resolve_self_corrections(raw_text)
    lang = detect_language(cleaned_text, language_hint)

    db = await get_connection()
    try:
        # Load existing session slots
        existing_slots = CivicSlots()
        async with db.execute(
            "SELECT current_slots_json, ephemeral FROM sessions WHERE session_id = ?", (sid,)
        ) as cur:
            srow = await cur.fetchone()
            if srow:
                existing_slots = CivicSlots(**json.loads(srow["current_slots_json"] or "{}"))
                ephemeral_mode = ephemeral_mode or bool(srow["ephemeral"])

        # Extract via Fast Groq (0.7s) first -> Gemini (multimodal photo or fallback) -> deterministic router
        llm_provider = "deterministic_civic_router"
        llm_res = None
        if not photo_bytes and cfg._is_set(cfg.groq_api_key):
            llm_res = await _groq_extract(cleaned_text, existing_slots, cfg.groq_api_key)
            if llm_res:
                llm_provider = "groq:openai/gpt-oss-120b"

        if not llm_res and cfg._is_set(cfg.gemini_api_key):
            llm_res = await _gemini_extract(cleaned_text, existing_slots, photo_bytes, cfg.gemini_api_key)
            if llm_res:
                llm_provider = "gemini-3.8-flash"

        if not llm_res and cfg._is_set(cfg.groq_api_key):
            llm_res = await _groq_extract(cleaned_text, existing_slots, cfg.groq_api_key)
            if llm_res:
                llm_provider = "groq:openai/gpt-oss-120b"

        det_intent, det_slots, _ = _deterministic_extract(cleaned_text, existing_slots)
        if llm_res:
            intent, slots, eng_translation, gemini_reply = llm_res
            # Preserve active grievance flow and deterministic safety/slot fallbacks
            if existing_slots.department and intent not in ("status_check", "grievance"):
                intent = "grievance"
            if det_intent in ("ekyc_medic", "bribe_report"):
                intent = det_intent
            if not slots.ward and det_slots.ward:
                slots.ward = det_slots.ward
            if not slots.landmark and det_slots.landmark:
                slots.landmark = det_slots.landmark
            if not slots.phone and det_slots.phone:
                slots.phone = det_slots.phone
            if not slots.when_occurred and det_slots.when_occurred:
                slots.when_occurred = det_slots.when_occurred
            if det_slots.department and det_slots.department != "Municipal General":
                slots.department = det_slots.department
            if det_slots.urgency == "CRITICAL":
                slots.urgency = "CRITICAL"
        else:
            intent, slots, eng_translation = det_intent, det_slots, _
            gemini_reply = ""

        # Force ephemeral mode for bribe reports (shared-device safety)
        if intent == "bribe_report":
            ephemeral_mode = True

        if not slots.phone and citizen_phone:
            slots.phone = citizen_phone

        evidence_photo_path = None
        if photo_bytes:
            evidence_photo_path, analysis_msg = analyze_evidence_file(photo_bytes, photo_filename)
            slots.evidence_checked = True
            slots.evidence_analysis = analysis_msg
            slots.incident_time = utc_now_iso()
            if slots.urgency == "MEDIUM":
                slots.urgency = "HIGH"
        elif any(k in cleaned_text.lower() for k in ("skip", "no photo", "no evidence", "illai", "nahi hai", "தவிர்", "छोड़ें", "स्किप", "వదిలేయండి", "ಬಿಡಿ")):
            slots.evidence_checked = True
            slots.evidence_analysis = f"Citizen skipped attachment | Logged at {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"
            slots.incident_time = slots.incident_time or utc_now_iso()

        ticket_out: TicketOut | None = None
        tracking_id: str | None = None
        matched_schemes: list[SchemeOut] = []
        missing_slots: list[str] = []
        sla_hours = sla_hours_for_urgency(slots.urgency)
        reply_text = gemini_reply

        pipe = get_language_pipeline(lang)

        if intent == "status_check":
            lookup_id = slots.tracking_id
            if lookup_id:
                async with db.execute(
                    "SELECT * FROM tickets WHERE tracking_id = ?", (lookup_id,)
                ) as cur:
                    trow = await cur.fetchone()
                if trow:
                    ticket_out = _row_to_ticket(trow)
                    tracking_id = ticket_out.tracking_id
                    reply_text = pipe.get_status_reply(
                        tracking_id=tracking_id,
                        status=ticket_out.status,
                        dept=ticket_out.department,
                        ward=ticket_out.ward,
                        assigned_officer=ticket_out.assigned_officer or "Ward Desk",
                    )
                else:
                    reply_text = pipe.get_ticket_not_found(lookup_id)
            else:
                missing_slots = ["tracking_id"]
                reply_text = pipe.get_ask_tracking_id()

        elif intent == "scheme_match":
            async with db.execute("SELECT * FROM schemes LIMIT 6") as cur:
                rows = await cur.fetchall()
            low = cleaned_text.lower()
            for r in rows:
                rules = json.loads(r["eligibility_rules_json"] or "{}")
                occ_list = rules.get("occupation", [])
                if any(o in low for o in occ_list) or ("60" in low and rules.get("min_age") == 60) or len(matched_schemes) < 2:
                    matched_schemes.append(
                        SchemeOut(
                            id=r["id"],
                            name=r["name"],
                            ministry=r["ministry"],
                            category=r["category"],
                            eligibility_rules=rules,
                            benefit_summary=r["benefit_summary"],
                            required_documents=json.loads(r["required_documents_json"] or "[]"),
                            state_scope=r["state_scope"],
                            statutory_fee=r["statutory_fee"],
                            sla_days=r["sla_days"],
                        )
                    )
            reply_text = pipe.get_scheme_reply([s.name for s in matched_schemes[:3]])

        elif intent == "ekyc_medic":
            reply_text = pipe.get_ekyc_reply()

        elif intent == "bribe_report":
            reply_text = pipe.get_bribe_alert_reply()

        elif intent == "grievance":
            if guided_flow and not slots.department:
                missing_slots.append("problem")
            if guided_flow and slots.department and not slots.when_occurred:
                missing_slots.append("when_occurred")
            if not slots.ward:
                missing_slots.append("ward")
            if not slots.landmark:
                missing_slots.append("landmark")
            if guided_flow and not slots.evidence_checked and not slots.phone:
                missing_slots.append("evidence")

            if "problem" in missing_slots:
                reply_text = _localized_problem_prompt(lang)
            elif "when_occurred" in missing_slots:
                reply_text = _localized_when_prompt(lang, slots.department, slots.category)
            elif "ward" in missing_slots or "landmark" in missing_slots:
                reply_text = _localized_followup(lang, missing_slots, slots.ward, slots.department)
            elif "evidence" in missing_slots:
                reply_text = _localized_evidence_prompt(lang, slots.department, slots.ward)
            else:
                tracking_id = await generate_tracking_id(db)
                effective_district = slots.district or district or "Coimbatore"
                slots.district = effective_district
                ckey = compute_cluster_key(slots.ward, slots.department or "Municipal General", slots.category or "Civic Grievance")
                now = utc_now_iso()
                deadline = (datetime.now(timezone.utc) + timedelta(hours=sla_hours)).isoformat()
                audit = [{"ts": now, "actor": "citizen_voice", "action": f"Filed {tracking_id} & dispatched to {effective_district} {slots.department} Gov Desk"}]
                try:
                    await db.execute(
                        """
                        INSERT INTO tickets (
                            tracking_id, citizen_name, phone_hash, citizen_phone, original_transcript,
                            cleaned_transcript, self_corrections_json, english_translation,
                            detected_language, department, category, district, ward, landmark,
                            urgency, status, reopen_count, cluster_key, cluster_count,
                            sla_deadline, citizen_id, assigned_officer, officer_notes,
                            evidence_photo_path, audit_log_json, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'SUBMITTED', 0, ?, 1, ?, ?, ?, NULL, ?, ?, ?, ?)
                        """,
                        (
                            tracking_id,
                            citizen_name or slots.citizen_name,
                            hash_phone(slots.phone) if slots.phone else None,
                            slots.phone,
                            raw_text,
                            cleaned_text,
                            json.dumps([c.model_dump() for c in corrections]),
                            eng_translation,
                            lang,
                            slots.department or "Municipal General",
                            slots.category or "Civic Grievance",
                            effective_district,
                            slots.ward,
                            slots.landmark,
                            slots.urgency,
                            ckey,
                            deadline,
                            citizen_id,
                            f"{effective_district} {slots.department or 'Ward'} Desk",
                            evidence_photo_path,
                            json.dumps(audit),
                            now,
                            now,
                        ),
                    )
                except Exception:
                    await db.execute(
                        """
                        INSERT INTO tickets (
                            tracking_id, citizen_name, phone_hash, original_transcript,
                            cleaned_transcript, self_corrections_json, english_translation,
                            detected_language, department, category, district, ward, landmark,
                            urgency, status, reopen_count, cluster_key, cluster_count,
                            sla_deadline, citizen_id, assigned_officer, officer_notes,
                            evidence_photo_path, audit_log_json, created_at, updated_at
                        ) VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'SUBMITTED', 0, ?, 1, ?, ?, ?, NULL, ?, ?, ?, ?)
                        """,
                        (
                            tracking_id,
                            citizen_name or slots.citizen_name,
                            raw_text,
                            cleaned_text,
                            json.dumps([c.model_dump() for c in corrections]),
                            eng_translation,
                            lang,
                            slots.department or "Municipal General",
                            slots.category or "Civic Grievance",
                            effective_district,
                            slots.ward,
                            slots.landmark,
                            slots.urgency,
                            ckey,
                            deadline,
                            citizen_id,
                            f"{effective_district} {slots.department or 'Ward'} Desk",
                            evidence_photo_path,
                            json.dumps(audit),
                            now,
                            now,
                        ),
                    )
                if citizen_id and slots.phone:
                    try:
                        await db.execute(
                            "UPDATE citizens SET phone = COALESCE(phone, ?), phone_hash = COALESCE(phone_hash, ?) WHERE id = ?",
                            (slots.phone, hash_phone(slots.phone), citizen_id),
                        )
                    except Exception:
                        pass
                cluster_cnt = await refresh_cluster_counts(db, ckey)
                async with db.execute("SELECT * FROM tickets WHERE tracking_id = ?", (tracking_id,)) as cur:
                    ticket_out = _row_to_ticket(await cur.fetchone())
                # Clear session slots after ticket creation
                slots = CivicSlots()
                reply_text = _localized_confirmation(lang, tracking_id, ticket_out.department, sla_hours, cluster_cnt, ticket_out.ward, district=effective_district)

        # Persist session state unless ephemeral
        await db.execute(
            """
            INSERT INTO sessions (session_id, intent, current_slots_json, missing_slots_json, conversation_history_json, language, ephemeral, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                intent = excluded.intent,
                current_slots_json = excluded.current_slots_json,
                missing_slots_json = excluded.missing_slots_json,
                language = excluded.language,
                ephemeral = excluded.ephemeral,
                updated_at = excluded.updated_at
            """,
            (
                sid,
                intent,
                slots.model_dump_json(),
                json.dumps(missing_slots),
                json.dumps([] if ephemeral_mode else [{"user": cleaned_text, "ai": reply_text}]),
                lang,
                1 if ephemeral_mode else 0,
                utc_now_iso(),
            ),
        )
        await db.commit()
    finally:
        await db.close()

    if ticket_out is not None and citizen_id is not None:
        await upsert_user_ticket(citizen_id, ticket_out.model_dump())

    tts_res = (
        await synthesize_speech(reply_text, language=lang, slow_tts=slow_tts, enable_edge_tts=False, settings=cfg)
        if not enable_tts
        else await synthesize_speech(reply_text, language=lang, slow_tts=slow_tts, settings=cfg)
    )

    return VoiceInteractResponse(
        session_id=sid,
        raw_transcript=raw_text,
        cleaned_transcript=cleaned_text,
        self_corrections=corrections,
        detected_language=lang,
        intent=intent,
        slots=slots,
        missing_slots=missing_slots,
        reply_text=reply_text,
        reply_audio_base64=tts_res.audio_base64,
        audio_mime_type=tts_res.mime_type,
        stt_provider=stt_provider,
        llm_provider=llm_provider,
        tts_provider=tts_res.provider,
        statutory_fee_text="Official Fee: Rs 0 (Free Public Service — Do Not Pay Any Agent)",
        sla_hours=sla_hours,
        tracking_id=tracking_id,
        ticket=ticket_out,
        matched_schemes=matched_schemes,
        ephemeral_mode=ephemeral_mode,
    )
