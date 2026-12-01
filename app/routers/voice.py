"""Voice and Text (including Wispr Flow Dictation) interaction endpoints."""

from fastapi import APIRouter, Depends, File, Form, Header, UploadFile

from app.config import Settings, get_settings
from app.database import get_connection
from app.models import TextInteractRequest, VoiceInteractResponse
from app.services.civic_brain import GREETINGS_BY_LANG, process_civic_turn
from app.services.language_pipelines import get_language_pipeline
from app.services.stt_service import transcribe_audio
from app.services.tts_service import synthesize_speech

router = APIRouter(prefix="/api", tags=["voice"])


async def _resolve_citizen(x_citizen_token: str | None) -> tuple[int | None, str | None, str | None, str | None]:
    if not x_citizen_token:
        return None, None, None, None
    db = await get_connection()
    try:
        async with db.execute(
            "SELECT id, district, full_name, phone FROM citizens WHERE session_token = ?", (x_citizen_token,)
        ) as cur:
            row = await cur.fetchone()
        if row:
            return row["id"], row["district"], row["full_name"], row["phone"]
        return None, None, None, None
    finally:
        await db.close()


@router.get("/voice/greet")
async def voice_greet(
    language: str = "hi",
    slow_tts: bool = False,
    settings: Settings = Depends(get_settings),
) -> dict:
    """Return a localized spoken welcome prompt when the citizen selects their language."""
    lang_key = (language or "hi")[:2].lower()
    if lang_key not in GREETINGS_BY_LANG:
        lang_key = "hi"
    pipe = get_language_pipeline(lang_key)
    text = pipe.get_greeting()
    tts_res = await synthesize_speech(text, language=lang_key, slow_tts=slow_tts, settings=settings)
    return {
        "language": lang_key,
        "greeting_text": text,
        "audio_base64": tts_res.audio_base64,
        "audio_mime_type": tts_res.mime_type,
        "tts_provider": tts_res.provider,
    }


@router.post("/text/interact", response_model=VoiceInteractResponse)
async def text_interact(
    req: TextInteractRequest,
    x_citizen_token: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> VoiceInteractResponse:
    """Process typed, browser-STT, or Wispr Flow dictated civic input."""
    cid, district, cname, cphone = await _resolve_citizen(x_citizen_token)
    return await process_civic_turn(
        raw_text=req.text,
        session_id=req.session_id,
        language_hint=req.language,
        stt_provider=req.source,
        ephemeral_mode=req.ephemeral_mode,
        slow_tts=req.slow_tts,
        guided_flow=req.guided_flow,
        citizen_id=cid,
        district=district,
        citizen_name=cname,
        citizen_phone=cphone,
        settings=settings,
    )


@router.post("/voice/interact", response_model=VoiceInteractResponse)
async def voice_interact(
    audio: UploadFile | None = File(default=None),
    photo: UploadFile | None = File(default=None),
    session_id: str | None = Form(default=None),
    language: str = Form(default="auto"),
    fallback_transcript: str = Form(default=""),
    ephemeral_mode: bool = Form(default=False),
    slow_tts: bool = Form(default=False),
    guided_flow: bool = Form(default=False),
    district: str | None = Form(default=None),
    x_citizen_token: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> VoiceInteractResponse:
    """Process multipart voice audio + optional hazard photo through STT -> Civic Brain -> TTS."""
    audio_bytes = await audio.read() if audio else b""
    photo_bytes = await photo.read() if photo else None

    stt_res = await transcribe_audio(
        audio_bytes=audio_bytes,
        filename=(audio.filename if audio and audio.filename else "audio.webm"),
        mime_type=(audio.content_type if audio and audio.content_type else "audio/webm"),
        language_hint=language,
        settings=settings,
    )

    transcript = stt_res.text or fallback_transcript.strip()
    if not transcript:
        from app.models import CivicSlots
        lang_key = (language if language != "auto" else "en")[:2].lower()
        no_audio_msg = {
            "ta": "உங்கள் குரல் தெளிவாகக் கேட்கவில்லை. மைக் பட்டனை அழுத்தி மீண்டும் பேசுங்கள்.",
            "hi": "Aapki awaaz saaf sunayi nahi di. Kripya mic dabakar dobara bolein.",
            "te": "మీ మాట స్పష్టంగా వినిపించలేదు. దయచేసి మైక్ నొక్కి మళ్లీ మాట్లాడండి.",
            "kn": "ನಿಮ್ಮ ಧ್ವನಿ ಸ್ಪಷ್ಟವಾಗಿ ಕೇಳಿಸಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮೈಕ್ ಒತ್ತಿ ಮತ್ತೆ ಮಾತನಾಡಿ.",
            "en": "I could not hear any speech clearly. Please tap the mic and speak your request.",
        }.get(lang_key, "I could not hear any speech clearly. Please tap the mic and speak your request.")
        tts_res = await synthesize_speech(no_audio_msg, language=lang_key, slow_tts=slow_tts, settings=settings)
        return VoiceInteractResponse(
            session_id=session_id or "no_speech",
            raw_transcript="",
            cleaned_transcript="",
            self_corrections=[],
            detected_language=lang_key,
            intent="general_help",
            slots=CivicSlots(),
            missing_slots=["speech"],
            reply_text=no_audio_msg,
            reply_audio_base64=tts_res.audio_base64,
            audio_mime_type=tts_res.mime_type,
            stt_provider=stt_res.provider,
            llm_provider="none",
            tts_provider=tts_res.provider,
        )

    cid, auth_district, cname, cphone = await _resolve_citizen(x_citizen_token)
    locked_lang = language[:2].lower() if (language and language != "auto") else stt_res.detected_language
    return await process_civic_turn(
        raw_text=transcript,
        session_id=session_id,
        language_hint=locked_lang,
        stt_provider=stt_res.provider,
        photo_bytes=photo_bytes,
        photo_filename=(photo.filename if photo and photo.filename else "evidence.jpg"),
        ephemeral_mode=ephemeral_mode,
        slow_tts=slow_tts,
        guided_flow=guided_flow,
        citizen_id=cid,
        district=district or auth_district,
        citizen_name=cname,
        citizen_phone=cphone,
        settings=settings,
    )
