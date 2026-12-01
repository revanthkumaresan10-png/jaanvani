"""Multi-model Speech-to-Text router with civic custom terms and circuit breakers."""

from dataclasses import dataclass
import httpx

from app.config import Settings, get_settings
from app.services.circuit_breaker import circuit_breaker

CIVIC_CUSTOM_TERMS = [
    "CPGRAMS",
    "Aadhaar",
    "Ration Card",
    "Panchayat",
    "Ward",
    "BESCOM",
    "BBMP",
    "MGNREGA",
    "PM-KISAN",
    "NPCI",
    "ABPS",
    "e-KYC",
    "JanVaani",
]


@dataclass
class STTResult:
    """Normalized transcription output from any STT provider."""

    text: str
    detected_language: str
    provider: str
    used_fallback: bool = False


async def transcribe_audio(
    audio_bytes: bytes,
    filename: str = "audio.webm",
    mime_type: str = "audio/webm",
    language_hint: str = "auto",
    settings: Settings | None = None,
) -> STTResult:
    """
    Transcribe citizen speech using tiered failover:
    Sarvam saaras:v4 -> Gemini 3.8 Flash Audio -> Groq whisper-large-v3-turbo -> Browser fallback.
    """
    cfg = settings or get_settings()

    if not audio_bytes:
        return STTResult(
            text="",
            detected_language=language_hint if language_hint != "auto" else "hi",
            provider="browser_fallback",
            used_fallback=True,
        )

    # 1. Sarvam AI saaras:v4 (best for 22 Indian languages + code-mixing)
    if cfg._is_set(cfg.sarvam_api_key) and circuit_breaker.allow_request("sarvam_stt"):
        try:
            text, lang = await _transcribe_sarvam(audio_bytes, filename, mime_type, cfg.sarvam_api_key)
            if text:
                circuit_breaker.record_success("sarvam_stt")
                return STTResult(text=text, detected_language=lang, provider="sarvam:saaras-v4")
        except Exception:
            circuit_breaker.record_failure("sarvam_stt")

    # 2. Groq whisper-large-v3-turbo (fast & reliable for browser audio/webm)
    if cfg._is_set(cfg.groq_api_key) and circuit_breaker.allow_request("groq_stt"):
        try:
            text, lang = await _transcribe_groq(audio_bytes, filename, language_hint, cfg.groq_api_key)
            if text:
                circuit_breaker.record_success("groq_stt")
                return STTResult(text=text, detected_language=lang, provider="groq:whisper-large-v3-turbo")
        except Exception:
            circuit_breaker.record_failure("groq_stt")

    # 3. Google Gemini 3.8 Flash multimodal audio
    if cfg._is_set(cfg.gemini_api_key) and circuit_breaker.allow_request("gemini_stt"):
        try:
            text, lang = await _transcribe_gemini(audio_bytes, mime_type, language_hint, cfg.gemini_api_key)
            if text:
                circuit_breaker.record_success("gemini_stt")
                return STTResult(text=text, detected_language=lang, provider="gemini-3.8-flash")
        except Exception:
            circuit_breaker.record_failure("gemini_stt")

    # 4. Zero-Key / Offline Fallback
    return STTResult(
        text="",
        detected_language=language_hint if language_hint != "auto" else "hi",
        provider="browser_fallback",
        used_fallback=True,
    )


async def _transcribe_sarvam(
    audio_bytes: bytes, filename: str, mime_type: str, api_key: str
) -> tuple[str, str]:
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            "https://api.sarvam.ai/speech-to-text",
            headers={"api-subscription-key": api_key},
            files={"file": (filename, audio_bytes, mime_type)},
            data={"model": "saaras:v4", "mode": "codemix"},
        )
        resp.raise_for_status()
        data = resp.json()
        return (data.get("transcript") or "").strip(), data.get("language_code", "hi")[:2]


async def _transcribe_gemini(
    audio_bytes: bytes, mime_type: str, language_hint: str, api_key: str
) -> tuple[str, str]:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    prompt = (
        "Transcribe this Indian civic-service voice recording accurately. "
        f"Preserve Hinglish/regional code-mixing and terms like: {', '.join(CIVIC_CUSTOM_TERMS)}. "
        f"Language hint: {language_hint}. Return ONLY the verbatim transcript text."
    )
    response = await client.aio.models.generate_content(
        model="gemini-3.8-flash",
        contents=[
            types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
            prompt,
        ],
    )
    transcript = (response.text or "").strip()
    lang = language_hint if language_hint != "auto" else "hi"
    return transcript, lang


async def _transcribe_groq(
    audio_bytes: bytes, filename: str, language_hint: str, api_key: str
) -> tuple[str, str]:
    from groq import AsyncGroq

    client = AsyncGroq(api_key=api_key)
    kwargs: dict = {
        "file": (filename, audio_bytes),
        "model": "whisper-large-v3-turbo",
        "prompt": ", ".join(CIVIC_CUSTOM_TERMS),
    }
    if language_hint != "auto":
        kwargs["language"] = language_hint[:2]
    res = await client.audio.transcriptions.create(**kwargs)
    return (getattr(res, "text", "") or "").strip(), (language_hint if language_hint != "auto" else "hi")
