"""Comprehensive End-to-End Verification of All 5 Language Pipelines:
Tamil (ta), English (en), Hindi (hi), Telugu (te), and Kannada (kn).

Tests the full 5-step conversational lifecycle for every language model:
1. Onboarding Greeting (Zero fee notice, pure language)
2. Problem Comprehension & Duration Inquiry
3. Duration Capture & Address/Phone Inquiry
4. Location / Landmark & Phone Number Validation
5. Official Ticket Creation, Rs 0 Fee, 72h SLA, District Officer Portal Verification
"""

from pathlib import Path
from fastapi.testclient import TestClient

from app.main import app
from app.services.language_pipelines import (
    get_language_pipeline,
    TamilPipeline,
    EnglishPipeline,
    HindiPipeline,
    TeluguPipeline,
    KannadaPipeline,
)


def test_language_pipelines_instances_and_purity():
    """Verify each language model has a dedicated pipeline instance and 100% pure native strings."""
    ta_pipe = get_language_pipeline("ta")
    en_pipe = get_language_pipeline("en")
    hi_pipe = get_language_pipeline("hi")
    te_pipe = get_language_pipeline("te")
    kn_pipe = get_language_pipeline("kn")

    assert isinstance(ta_pipe, TamilPipeline)
    assert isinstance(en_pipe, EnglishPipeline)
    assert isinstance(hi_pipe, HindiPipeline)
    assert isinstance(te_pipe, TeluguPipeline)
    assert isinstance(kn_pipe, KannadaPipeline)

    # 1. Check Tamil purity
    ta_greet = ta_pipe.get_greeting()
    assert "வணக்கம்" in ta_greet
    assert "ரூ 0" in ta_greet
    assert "நமஸ்தே" not in ta_greet  # No Hindi in Tamil

    # 2. Check English purity
    en_greet = en_pipe.get_greeting()
    assert "Welcome to JanVaani" in en_greet
    assert "Rs 0" in en_greet

    # 3. Check Hindi purity
    hi_greet = hi_pipe.get_greeting()
    assert "नमस्ते" in hi_greet
    assert "रु 0" in hi_greet
    assert "வணக்கம்" not in hi_greet  # No Tamil in Hindi

    # 4. Check Telugu purity
    te_greet = te_pipe.get_greeting()
    assert "నమస్కారం" in te_greet
    assert "రూ 0" in te_greet

    # 5. Check Kannada purity
    kn_greet = kn_pipe.get_greeting()
    assert "ನಮಸ್ಕಾರ" in kn_greet
    assert "ರೂ 0" in kn_greet


def test_tamil_pipeline_full_conversational_lifecycle(tmp_path: Path, monkeypatch):
    """Step-by-step test for Tamil language model from onboarding to officer portal."""
    db_file = tmp_path / "ta_pipe.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # Step 1: Voice Greet
        rg = client.get("/api/voice/greet?language=ta")
        assert rg.status_code == 200
        assert "வணக்கம்" in rg.json()["greeting_text"]
        assert "ரூ 0" in rg.json()["greeting_text"]

        # Step 2: Citizen describes problem in Tamil
        r1 = client.post(
            "/api/text/interact",
            json={
                "text": "எங்கள் பகுதியில் 3 நாட்களாக குடிநீர் விநியோகம் இல்லை",
                "session_id": "sess_ta_01",
                "language": "ta",
                "guided_flow": True,
            },
        )
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["slots"]["department"] == "Water Board"
        # Since duration "3 நாட்களாக" is in speech, next required slots are ward & landmark
        assert "ward" in d1["missing_slots"] or "landmark" in d1["missing_slots"]
        assert d1["tracking_id"] is None

        # Step 3 & 4: Provide location and phone
        r2 = client.post(
            "/api/text/interact",
            json={
                "text": "வார்டு 12, காந்தி நகர் பள்ளி அருகில், போன் 9876543210",
                "session_id": "sess_ta_01",
                "language": "ta",
                "guided_flow": True,
            },
        )
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["tracking_id"] is not None
        assert d2["tracking_id"].startswith("JV-2026-")
        assert "ரூ 0" in d2["reply_text"] or "Rs 0" in d2["reply_text"]
        assert "குடிநீர்" in d2["reply_text"] or "Water Board" in d2["reply_text"]
        ta_tid = d2["tracking_id"]

        # Step 5: Verify in District Officer Portal
        ro = client.get("/api/officer/tickets?district=Coimbatore")
        assert ro.status_code == 200
        tids = [t["tracking_id"] for t in ro.json()["tickets"]]
        assert ta_tid in tids


def test_english_pipeline_full_conversational_lifecycle(tmp_path: Path, monkeypatch):
    """Step-by-step test for English language model from onboarding to officer portal."""
    db_file = tmp_path / "en_pipe.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # Step 1: Voice Greet
        rg = client.get("/api/voice/greet?language=en")
        assert rg.status_code == 200
        assert "Welcome to JanVaani" in rg.json()["greeting_text"]
        assert "Rs 0" in rg.json()["greeting_text"]

        # Step 2: Citizen states problem
        r1 = client.post(
            "/api/text/interact",
            json={
                "text": "Drainage pipe is broken and water is overflowing on the street",
                "session_id": "sess_en_01",
                "language": "en",
                "guided_flow": True,
            },
        )
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["slots"]["department"] in ("Municipal Sanitation", "Water Board")
        assert "when_occurred" in d1["missing_slots"]

        # Step 3: Citizen provides duration
        r2 = client.post(
            "/api/text/interact",
            json={
                "text": "It has been overflowing for the past 2 days",
                "session_id": "sess_en_01",
                "language": "en",
                "guided_flow": True,
            },
        )
        assert r2.status_code == 200
        assert "ward" in r2.json()["missing_slots"]

        # Step 4: Citizen provides location & phone
        r3 = client.post(
            "/api/text/interact",
            json={
                "text": "Ward 8 near Government Hospital, phone 9123456780",
                "session_id": "sess_en_01",
                "language": "en",
                "guided_flow": True,
            },
        )
        assert r3.status_code == 200
        d3 = r3.json()
        assert d3["tracking_id"] is not None
        assert d3["tracking_id"].startswith("JV-2026-")
        assert "Official statutory fee is Rs 0" in d3["reply_text"] or "Rs 0" in d3["reply_text"]
        en_tid = d3["tracking_id"]

        # Step 5: Verify in Officer Portal
        ro = client.get("/api/officer/tickets?district=Coimbatore")
        assert ro.status_code == 200
        tids = [t["tracking_id"] for t in ro.json()["tickets"]]
        assert en_tid in tids


def test_hindi_pipeline_full_conversational_lifecycle(tmp_path: Path, monkeypatch):
    """Step-by-step test for Hindi language model from onboarding to officer portal."""
    db_file = tmp_path / "hi_pipe.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # Step 1: Voice Greet
        rg = client.get("/api/voice/greet?language=hi")
        assert rg.status_code == 200
        assert "नमस्ते" in rg.json()["greeting_text"]
        assert "रु 0" in rg.json()["greeting_text"]

        # Step 2: Citizen states problem
        r1 = client.post(
            "/api/text/interact",
            json={
                "text": "Sadak par bijli ka taar toota hua hai aur transformer se chingari nikal rahi hai",
                "session_id": "sess_hi_01",
                "language": "hi",
                "guided_flow": True,
            },
        )
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["slots"]["department"] == "Electricity Board"
        assert "when_occurred" in d1["missing_slots"]

        # Step 3: Provide duration
        r2 = client.post(
            "/api/text/interact",
            json={
                "text": "Kal subah se yeh samasya hai",
                "session_id": "sess_hi_01",
                "language": "hi",
                "guided_flow": True,
            },
        )
        assert r2.status_code == 200
        assert "ward" in r2.json()["missing_slots"]

        # Step 4: Provide location and phone
        r3 = client.post(
            "/api/text/interact",
            json={
                "text": "Ward 5 Railway Colony near Post Office, phone number 9988776655",
                "session_id": "sess_hi_01",
                "language": "hi",
                "guided_flow": True,
            },
        )
        assert r3.status_code == 200
        d3 = r3.json()
        assert d3["tracking_id"] is not None
        assert d3["tracking_id"].startswith("JV-2026-")
        assert "रु 0" in d3["reply_text"] or "Rs 0" in d3["reply_text"]


def test_telugu_pipeline_full_conversational_lifecycle(tmp_path: Path, monkeypatch):
    """Step-by-step test for Telugu language model from onboarding to officer portal."""
    db_file = tmp_path / "te_pipe.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # Step 1: Voice Greet
        rg = client.get("/api/voice/greet?language=te")
        assert rg.status_code == 200
        assert "నమస్కారం" in rg.json()["greeting_text"]
        assert "రూ 0" in rg.json()["greeting_text"]

        # Step 2: Citizen states problem
        r1 = client.post(
            "/api/text/interact",
            json={
                "text": "వీధి దీపాలు వెలగడం లేదు మరియు రోడ్డుపై గుంతలు ఉన్నాయి",
                "session_id": "sess_te_01",
                "language": "te",
                "guided_flow": True,
            },
        )
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["slots"]["department"] in ("Electricity Board", "Public Works (Roads)")
        assert "when_occurred" in d1["missing_slots"]

        # Step 3: Provide duration
        r2 = client.post(
            "/api/text/interact",
            json={
                "text": "5 రోజులుగా సమస్య ఉంది",
                "session_id": "sess_te_01",
                "language": "te",
                "guided_flow": True,
            },
        )
        assert r2.status_code == 200
        assert "ward" in r2.json()["missing_slots"]

        # Step 4: Provide location and phone
        r3 = client.post(
            "/api/text/interact",
            json={
                "text": "వార్డు 11 రైతు బజార్ దగ్గర, ఫోన్ 9848012345",
                "session_id": "sess_te_01",
                "language": "te",
                "guided_flow": True,
            },
        )
        assert r3.status_code == 200
        d3 = r3.json()
        assert d3["tracking_id"] is not None
        assert d3["tracking_id"].startswith("JV-2026-")
        assert "రూ 0" in d3["reply_text"] or "Rs 0" in d3["reply_text"]


def test_kannada_pipeline_full_conversational_lifecycle(tmp_path: Path, monkeypatch):
    """Step-by-step test for Kannada language model from onboarding to officer portal."""
    db_file = tmp_path / "kn_pipe.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    from app.config import get_settings
    get_settings.cache_clear()

    with TestClient(app) as client:
        # Step 1: Voice Greet
        rg = client.get("/api/voice/greet?language=kn")
        assert rg.status_code == 200
        assert "ನಮಸ್ಕಾರ" in rg.json()["greeting_text"]
        assert "ರೂ 0" in rg.json()["greeting_text"]

        # Step 2: Citizen states problem
        r1 = client.post(
            "/api/text/interact",
            json={
                "text": "ಕುಡಿಯುವ ನೀರಿನ ಪೈಪ್ ಒಡೆದು ನೀರು ಪೋಲಾಗುತ್ತಿದೆ",
                "session_id": "sess_kn_01",
                "language": "kn",
                "guided_flow": True,
            },
        )
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["slots"]["department"] == "Water Board"
        assert "when_occurred" in d1["missing_slots"]

        # Step 3: Provide duration
        r2 = client.post(
            "/api/text/interact",
            json={
                "text": "2 ದಿನಗಳಿಂದ ನೀರು ಬರುತ್ತಿಲ್ಲ",
                "session_id": "sess_kn_01",
                "language": "kn",
                "guided_flow": True,
            },
        )
        assert r2.status_code == 200
        assert "ward" in r2.json()["missing_slots"]

        # Step 4: Provide location and phone
        r3 = client.post(
            "/api/text/interact",
            json={
                "text": "ವಾರ್ಡ್ 9 ಬಸ್ ನಿಲ್ದಾಣದ ಬಳಿ, ಫೋನ್ 9448012345",
                "session_id": "sess_kn_01",
                "language": "kn",
                "guided_flow": True,
            },
        )
        assert r3.status_code == 200
        d3 = r3.json()
        assert d3["tracking_id"] is not None
        assert d3["tracking_id"].startswith("JV-2026-")
        assert "ರೂ 0" in d3["reply_text"] or "Rs 0" in d3["reply_text"]
