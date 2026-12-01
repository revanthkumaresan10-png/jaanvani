"""Proactive Welfare Scheme matcher and Estonia Once-Only life-event trigger endpoints."""

import json

from fastapi import APIRouter, HTTPException

from app.database import get_connection
from app.models import LifeEventRequest, SchemeMatchRequest, SchemeOut
from app.services.tts_service import synthesize_speech

router = APIRouter(prefix="/api/schemes", tags=["schemes"])


def _row_to_scheme(r) -> SchemeOut:
    return SchemeOut(
        id=r["id"],
        name=r["name"],
        ministry=r["ministry"],
        category=r["category"],
        eligibility_rules=json.loads(r["eligibility_rules_json"] or "{}"),
        benefit_summary=r["benefit_summary"],
        required_documents=json.loads(r["required_documents_json"] or "[]"),
        state_scope=r["state_scope"],
        statutory_fee=r["statutory_fee"],
        sla_days=r["sla_days"],
    )


def _matches_profile(scheme: SchemeOut, req: SchemeMatchRequest) -> bool:
    rules = scheme.eligibility_rules
    if scheme.state_scope != "ALL" and req.state.upper() not in ("ALL", scheme.state_scope.upper()):
        return False
    if "min_age" in rules and req.age is not None and req.age < int(rules["min_age"]):
        return False
    if "max_age" in rules and req.age is not None and req.age > int(rules["max_age"]):
        return False
    if rules.get("bpl") is True and req.bpl is False:
        return False
    if "gender" in rules and req.gender and rules["gender"].lower() != req.gender.lower():
        return False
    if "occupation" in rules and req.occupation:
        occ_low = req.occupation.lower()
        if not any(o in occ_low or occ_low in o for o in rules["occupation"]):
            return False
    if req.query_text:
        q = req.query_text.lower()
        hay = f"{scheme.name} {scheme.category} {scheme.benefit_summary}".lower()
        if any(w in hay for w in q.split() if len(w) > 3):
            return True
    return True


@router.get("", response_model=list[SchemeOut])
async def list_schemes() -> list[SchemeOut]:
    """List all seeded Indian central and state welfare schemes."""
    db = await get_connection()
    try:
        async with db.execute("SELECT * FROM schemes ORDER BY id ASC") as cur:
            rows = await cur.fetchall()
        return [_row_to_scheme(r) for r in rows]
    finally:
        await db.close()


@router.post("/match")
async def match_schemes(req: SchemeMatchRequest) -> dict:
    """Match eligible schemes for a citizen profile and return spoken summary."""
    db = await get_connection()
    try:
        async with db.execute("SELECT * FROM schemes ORDER BY id ASC") as cur:
            all_schemes = [_row_to_scheme(r) for r in await cur.fetchall()]
    finally:
        await db.close()

    matched = [s for s in all_schemes if _matches_profile(s, req)]
    if not matched:
        matched = all_schemes[:2]

    names = ", ".join(s.name for s in matched[:3])
    spoken = f"You qualify for {len(matched)} schemes including {names}. Statutory application fee is Rs 0."
    return {
        "matched_schemes": matched,
        "spoken_summary": spoken,
        "statutory_fee_text": "Official Fee: Rs 0 (Free Public Service)",
    }


@router.post("/life-event")
async def trigger_life_event(req: LifeEventRequest) -> dict:
    """
    Estonia Once-Only Proactive Benefit Push:
    Updates household profile on a life event (e.g., turning 60, crop loss) and
    proactively generates a spoken eligibility alert.
    """
    db = await get_connection()
    try:
        async with db.execute("SELECT * FROM households WHERE id = ?", (req.household_id,)) as cur:
            hrow = await cur.fetchone()
        if not hrow:
            raise HTTPException(status_code=404, detail=f"Household {req.household_id} not found")

        profile = json.loads(hrow["profile_json"] or "{}")
        triggers = json.loads(hrow["life_event_triggers_json"] or "[]")
        if req.event_type == "turned_60":
            profile["age"] = max(int(profile.get("age", 60)), 60)
        elif req.event_type == "crop_loss":
            profile["occupation"] = "farmer"
        triggers.append(req.event_type)

        await db.execute(
            "UPDATE households SET profile_json = ?, life_event_triggers_json = ? WHERE id = ?",
            (json.dumps(profile), json.dumps(triggers), req.household_id),
        )
        await db.commit()

        async with db.execute("SELECT * FROM schemes ORDER BY id ASC") as cur:
            all_schemes = [_row_to_scheme(r) for r in await cur.fetchall()]
    finally:
        await db.close()

    match_req = SchemeMatchRequest(
        age=profile.get("age"),
        occupation=profile.get("occupation"),
        state=profile.get("state", "ALL"),
        bpl=profile.get("bpl"),
        gender=profile.get("gender"),
    )
    unlocked = [s for s in all_schemes if _matches_profile(s, match_req)]
    if req.event_type == "crop_loss":
        unlocked = [s for s in all_schemes if "Fasal" in s.name or "KISAN" in s.name] or unlocked
    elif req.event_type == "child_birth":
        unlocked = [s for s in all_schemes if "Matru" in s.name] or unlocked

    top_names = ", ".join(s.name for s in unlocked[:2])
    alert_text = (
        f"Proactive JanVaani Alert for {profile.get('name', 'Citizen')}: "
        f"Life event '{req.event_type}' unlocked {top_names}. Say Apply to pre-fill your Rs 0 packet."
    )
    tts_res = await synthesize_speech(alert_text, language="en")
    return {
        "household_id": req.household_id,
        "profile": profile,
        "event_type": req.event_type,
        "unlocked_schemes": unlocked,
        "alert_text": alert_text,
        "alert_audio_base64": tts_res.audio_base64,
        "tts_provider": tts_res.provider,
    }
