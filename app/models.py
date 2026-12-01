"""Pydantic schemas for JanVaani API requests, responses, and domain models."""

from typing import Any, Literal
from pydantic import BaseModel, Field


IntentType = Literal[
    "grievance",
    "status_check",
    "scheme_match",
    "ekyc_medic",
    "bribe_report",
    "general_help",
]

UrgencyLevel = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]

TicketStatus = Literal[
    "SUBMITTED",
    "IN_PROGRESS",
    "PENDING_VERIFY",
    "RESOLVED",
    "REOPENED_DISPUTE",
    "ESCALATED_NODAL",
]


class SelfCorrection(BaseModel):
    """Represents a mid-sentence spoken correction resolved by the pipeline."""

    original: str
    corrected: str


class CivicSlots(BaseModel):
    """Structured civic grievance or service slots extracted from speech."""

    department: str | None = None
    category: str | None = None
    district: str | None = None
    ward: str | None = None
    landmark: str | None = None
    urgency: UrgencyLevel = "MEDIUM"
    citizen_name: str | None = None
    phone: str | None = None
    summary: str | None = None
    tracking_id: str | None = None
    when_occurred: str | None = None
    evidence_checked: bool = False
    evidence_analysis: str | None = None
    incident_time: str | None = None


class TextInteractRequest(BaseModel):
    """Input payload for typed or Wispr Flow dictated interactions."""

    text: str = Field(..., min_length=1)
    session_id: str | None = None
    language: str = "auto"
    source: Literal["wispr_flow", "typed", "browser_stt", "2g_simulator"] = "typed"
    ephemeral_mode: bool = False
    slow_tts: bool = False
    guided_flow: bool = False


class TicketOut(BaseModel):
    """Public and officer view of a civic ticket."""

    id: int
    tracking_id: str
    citizen_name: str | None = None
    original_transcript: str
    cleaned_transcript: str
    self_corrections: list[SelfCorrection] = Field(default_factory=list)
    english_translation: str
    detected_language: str
    department: str
    category: str
    district: str = "Coimbatore"
    ward: str
    landmark: str | None = None
    urgency: UrgencyLevel
    status: TicketStatus
    reopen_count: int = 0
    cluster_key: str
    cluster_count: int = 1
    sla_deadline: str
    citizen_id: int | None = None
    citizen_user_id: str | None = None
    citizen_phone: str | None = None
    citizen_email: str | None = None
    citizen_kyc_verified: bool = False
    citizen_district: str | None = None
    assigned_officer: str | None = None
    officer_notes: str | None = None
    evidence_photo_path: str | None = None
    created_at: str
    updated_at: str


class SchemeOut(BaseModel):
    """Welfare scheme record."""

    id: int
    name: str
    ministry: str
    category: str
    eligibility_rules: dict[str, Any] = Field(default_factory=dict)
    benefit_summary: str
    required_documents: list[str] = Field(default_factory=list)
    state_scope: str
    statutory_fee: int = 0
    sla_days: int = 15


class VoiceInteractResponse(BaseModel):
    """Unified response for voice and text interactions."""

    session_id: str
    raw_transcript: str
    cleaned_transcript: str
    self_corrections: list[SelfCorrection] = Field(default_factory=list)
    detected_language: str
    intent: IntentType
    slots: CivicSlots
    missing_slots: list[str] = Field(default_factory=list)
    reply_text: str
    reply_audio_base64: str | None = None
    audio_mime_type: str | None = None
    stt_provider: str
    llm_provider: str
    tts_provider: str
    statutory_fee_text: str = "Official Fee: Rs 0 (Free Public Service)"
    sla_hours: int = 72
    tracking_id: str | None = None
    ticket: TicketOut | None = None
    matched_schemes: list[SchemeOut] = Field(default_factory=list)
    ephemeral_mode: bool = False


class OfficerTicketUpdate(BaseModel):
    """Officer update payload for triage and resolution."""

    status: TicketStatus
    assigned_officer: str | None = None
    officer_notes: str | None = None


class OfficerTokenCreate(BaseModel):
    """Admin / Officer direct grievance token generation & storage payload."""

    citizen_name: str | None = "Walk-in Citizen"
    citizen_phone: str | None = None
    district: str = "Coimbatore"
    ward: str = "Ward 1"
    department: str = "Public Works (Roads)"
    category: str = "general"
    urgency: UrgencyLevel = "MEDIUM"
    description: str = Field(..., min_length=3)
    landmark: str | None = None
    officer_notes: str | None = None


class CitizenVerifyRequest(BaseModel):
    """Citizen confirmation or dispute on a PENDING_VERIFY ticket."""

    confirmed: bool
    feedback_text: str | None = None


class WardVouchRequest(BaseModel):
    """Neighbor ward audit vouch for anti-paper-closure verification."""

    household_phone: str = Field(..., min_length=6)
    ward: str
    still_broken: bool = True


class SchemeMatchRequest(BaseModel):
    """Profile-based or spoken scheme eligibility query."""

    age: int | None = None
    occupation: str | None = None
    state: str = "ALL"
    bpl: bool | None = None
    gender: str | None = None
    query_text: str | None = None


class LifeEventRequest(BaseModel):
    """Simulate a proactive life-event trigger (Estonia Once-Only style)."""

    household_id: int = 1
    event_type: Literal["turned_60", "crop_loss", "child_birth"] = "turned_60"


class MissedCallRequest(BaseModel):
    """2G feature-phone missed-call bridge simulator payload."""

    phone_number: str = Field(..., min_length=6)
    spoken_query: str = Field(..., min_length=2)
    language: str = "hi"


class BribeReportRequest(BaseModel):
    """Strictly PII-free anonymous bribe / extortion report."""

    ward: str
    office_type: str
    officer_role: str = "Office Staff / Agent"
    demanded_amount: int = Field(..., ge=0)
    service_type: str = "General Civic Service"


class WisprSyncRequest(BaseModel):
    """Import field inspection notes from Wispr Flow MCP / Scratchpad."""

    officer_id: str = "OFF-WARD14"
    ward: str = "Ward 14"
    title: str
    summary: str
    source: Literal["wispr_mcp", "manual"] = "wispr_mcp"


class OtpRequest(BaseModel):
    phone: str = Field(..., min_length=6)
    district: str = "Coimbatore"


class OtpVerifyRequest(BaseModel):
    phone: str = Field(..., min_length=6)
    code: str = Field(..., min_length=4, max_length=8)
    full_name: str | None = None
    district: str = "Coimbatore"


class GoogleAuthRequest(BaseModel):
    email: str = "citizen.demo@gmail.com"
    full_name: str = "Citizen User"
    phone: str | None = None
    district: str = "Coimbatore"


class KycVerifyRequest(BaseModel):
    full_name: str = Field(..., min_length=2)
    aadhaar_last4: str = Field(..., min_length=4, max_length=4)


class CitizenOut(BaseModel):
    id: int
    user_id: str | None = None
    phone: str | None = None
    google_email: str | None = None
    full_name: str | None = None
    district: str = "Coimbatore"
    kyc_verified: bool = False
    kyc_last4: str | None = None


class CitizenRegisterRequest(BaseModel):
    user_id: str = Field(..., min_length=3)
    password: str = Field(..., min_length=4)
    phone: str = Field(..., min_length=6)
    full_name: str = Field(..., min_length=2)
    district: str = "Coimbatore"


class CitizenLoginRequest(BaseModel):
    user_id: str = Field(..., min_length=3)
    password: str = Field(..., min_length=4)


class OfficerLoginRequest(BaseModel):
    officer_id: str
    password: str


class OfficerOut(BaseModel):
    id: int
    officer_id: str
    full_name: str
    district: str
    department: str
