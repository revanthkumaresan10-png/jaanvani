"""Module 3 Integration Tests: Circuit Breaker, STT & TTS Failover."""

import asyncio

from app.config import Settings
from app.services.circuit_breaker import ProviderCircuitBreaker
from app.services.stt_service import CIVIC_CUSTOM_TERMS, transcribe_audio
from app.services.tts_service import EDGE_VOICES, synthesize_speech


def test_circuit_breaker_lifecycle():
    cb = ProviderCircuitBreaker(failure_threshold=2, recovery_timeout_sec=0.05)
    assert cb.state("test_prov") == "CLOSED"
    assert cb.allow_request("test_prov") is True

    cb.record_failure("test_prov")
    assert cb.state("test_prov") == "CLOSED"

    cb.record_failure("test_prov")
    assert cb.state("test_prov") == "OPEN"
    assert cb.allow_request("test_prov") is False

    import time
    time.sleep(0.06)
    assert cb.state("test_prov") == "HALF_OPEN"
    assert cb.allow_request("test_prov") is True

    cb.record_success("test_prov")
    assert cb.state("test_prov") == "CLOSED"


def test_stt_zero_key_fallback_never_crashes():
    zero_settings = Settings(
        _env_file=None,
        gemini_api_key="",
        sarvam_api_key="",
        groq_api_key="",
    )

    async def _run():
        res = await transcribe_audio(b"dummy-audio", settings=zero_settings)
        assert res.used_fallback is True
        assert res.provider == "browser_fallback"
        assert "CPGRAMS" in CIVIC_CUSTOM_TERMS

    asyncio.run(_run())


def test_tts_zero_key_browser_fallback():
    zero_settings = Settings(
        _env_file=None,
        gemini_api_key="",
        sarvam_api_key="",
        groq_api_key="",
    )

    async def _run():
        res = await synthesize_speech(
            "Aapki complaint darj ho gayi hai.",
            language="hi",
            slow_tts=True,
            enable_edge_tts=False,
            settings=zero_settings,
        )
        assert res.provider == "browser_speech_synthesis"
        assert res.audio_base64 is None
        assert "ta" in EDGE_VOICES and "te" in EDGE_VOICES

    asyncio.run(_run())
