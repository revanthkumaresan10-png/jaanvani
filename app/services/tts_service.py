"""Multi-model Text-to-Speech router with Indic neural voices and Elderly 0.85x preset."""

import base64
from dataclasses import dataclass
import httpx

from app.config import Settings, get_settings
from app.services.circuit_breaker import circuit_breaker

EDGE_VOICES = {
    "hi": "hi-IN-SwaraNeural",
    "ta": "ta-IN-PallaviNeural",
    "te": "te-IN-ShrutiNeural",
    "kn": "kn-IN-SapnaNeural",
    "en": "en-IN-NeerjaNeural",
}

SARVAM_LANG_CODES = {
    "hi": "hi-IN",
    "ta": "ta-IN",
    "te": "te-IN",
    "kn": "kn-IN",
    "en": "en-IN",
}


@dataclass
class TTSResult:
    """Normalized TTS output."""

    audio_base64: str | None
    mime_type: str | None
    provider: str


async def synthesize_speech(
    text: str,
    language: str = "hi",
    slow_tts: bool = False,
    enable_edge_tts: bool = True,
    settings: Settings | None = None,
) -> TTSResult:
    """
    Synthesize spoken reply using tiered failover:
    Sarvam bulbul:v4-flash -> edge-tts (local/MVP neural) -> Browser speechSynthesis fallback.
    """
    cfg = settings or get_settings()
    clean_text = (text or "").strip()
    if not clean_text:
        return TTSResult(audio_base64=None, mime_type=None, provider="browser_speech_synthesis")

    lang_key = (language or "hi")[:2].lower()
    if lang_key not in EDGE_VOICES:
        lang_key = "hi"

    # 1. Sarvam AI bulbul:v4-flash (<250ms TTFA Indic neural TTS)
    if cfg._is_set(cfg.sarvam_api_key) and circuit_breaker.allow_request("sarvam_tts"):
        try:
            b64 = await _tts_sarvam(clean_text, lang_key, slow_tts, cfg.sarvam_api_key)
            circuit_breaker.record_success("sarvam_tts")
            return TTSResult(audio_base64=b64, mime_type="audio/wav", provider="sarvam:bulbul-v4-flash")
        except Exception:
            circuit_breaker.record_failure("sarvam_tts")

    # 2. Local/Dev neural fallback via edge-tts
    if enable_edge_tts and circuit_breaker.allow_request("edge_tts"):
        try:
            b64 = await _tts_edge(clean_text, lang_key, slow_tts)
            circuit_breaker.record_success("edge_tts")
            return TTSResult(audio_base64=b64, mime_type="audio/mpeg", provider="edge-tts")
        except Exception:
            circuit_breaker.record_failure("edge_tts")

    # 3. Zero-key / Offline Browser speechSynthesis fallback
    return TTSResult(audio_base64=None, mime_type=None, provider="browser_speech_synthesis")


async def _tts_sarvam(text: str, lang_key: str, slow_tts: bool, api_key: str) -> str:
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            "https://api.sarvam.ai/text-to-speech",
            headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
            json={
                "inputs": [text[:500]],
                "target_language_code": SARVAM_LANG_CODES.get(lang_key, "hi-IN"),
                "model": "bulbul:v4-flash",
                "pace": 0.85 if slow_tts else 1.0,
            },
        )
        resp.raise_for_status()
        audios = resp.json().get("audios") or []
        if not audios:
            raise ValueError("Empty audio returned by Sarvam TTS")
        return audios[0]


async def _tts_edge(text: str, lang_key: str, slow_tts: bool) -> str:
    import edge_tts

    voice = EDGE_VOICES.get(lang_key, "hi-IN-SwaraNeural")
    rate = "-15%" if slow_tts else "+0%"
    communicate = edge_tts.Communicate(text[:600], voice=voice, rate=rate)
    chunks: list[bytes] = []
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio":
            chunks.append(chunk["data"])
    if not chunks:
        raise ValueError("No audio chunks from edge-tts")
    return base64.b64encode(b"".join(chunks)).decode("ascii")
