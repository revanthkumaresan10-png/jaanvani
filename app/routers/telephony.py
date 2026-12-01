"""Zero-Data 2G Feature-Phone Missed-Call Voice Bridge simulator endpoint."""

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.models import MissedCallRequest
from app.services.civic_brain import process_civic_turn

router = APIRouter(prefix="/api/telephony", tags=["telephony"])


@router.post("/missed-call")
async def simulate_missed_call(
    req: MissedCallRequest,
    settings: Settings = Depends(get_settings),
) -> dict:
    """
    Simulate a 1-ring missed call from a 2G feature phone:
    triggers instant outbound voice callback + conversational intake + SMS receipt preview.
    """
    interaction = await process_civic_turn(
        raw_text=req.spoken_query,
        language_hint=req.language,
        stt_provider="2g_missed_call_ivr",
        settings=settings,
    )
    digits = "".join(c for c in req.phone_number if c.isdigit())
    masked = f"******{digits[-4:]}" if len(digits) >= 4 else "******"
    tid = interaction.tracking_id or "PENDING-SLOT"
    sms_preview = (
        f"JanVaani SMS to {masked}: Ticket {tid} | Fee: Rs 0 | "
        f"Reply: {interaction.reply_text[:110]}"
    )
    return {
        "callback_initiated": True,
        "channel": "2G_PSTN_MISSED_CALL_CALLBACK",
        "phone_masked": masked,
        "sms_preview": sms_preview,
        "interaction": interaction,
    }
