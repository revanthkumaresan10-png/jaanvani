"""Bilingual Official Grievance & NPCI Correction PDF generator using fpdf2 + uharfbuzz."""

from pathlib import Path
import re

from fpdf import FPDF

from app.models import TicketOut

FONTS_DIR = Path(__file__).resolve().parent.parent.parent / "assets" / "fonts"


def _pick_script_font(text: str) -> tuple[str, str, str]:
    """Return (font_family, harfbuzz_script, harfbuzz_lang) for Indic or Latin text."""
    if re.search(r"[\u0900-\u097F]", text):
        return ("NotoDeva", "deva", "hin")
    if re.search(r"[\u0B80-\u0BFF]", text):
        return ("NotoTamil", "taml", "tam")
    if re.search(r"[\u0C00-\u0C7F]", text):
        return ("NotoTelugu", "telu", "tel")
    if re.search(r"[\u0C80-\u0CFF]", text):
        return ("NotoKannada", "knda", "kan")
    return ("NotoSans", "latn", "eng")


def _init_pdf() -> tuple[FPDF, set[str]]:
    """Create FPDF instance and register bundled Noto Indic fonts if available."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    registered: set[str] = set()
    font_map = {
        "NotoSans": FONTS_DIR / "NotoSans-Regular.ttf",
        "NotoDeva": FONTS_DIR / "NotoSansDevanagari-Regular.ttf",
        "NotoTamil": FONTS_DIR / "NotoSansTamil-Regular.ttf",
        "NotoTelugu": FONTS_DIR / "NotoSansTelugu-Regular.ttf",
        "NotoKannada": FONTS_DIR / "NotoSansKannada-Regular.ttf",
    }
    for family, path in font_map.items():
        if path.exists() and path.stat().st_size > 10_000:
            try:
                pdf.add_font(family, "", str(path))
                registered.add(family)
            except Exception:
                pass

    try:
        pdf.set_text_shaping(True)
    except Exception:
        pass

    return pdf, registered


def _safe_set_font(pdf: FPDF, registered: set[str], family: str, size: int, style: str = "") -> None:
    if family in registered:
        pdf.set_font(family, "", size)
    elif "NotoSans" in registered:
        pdf.set_font("NotoSans", "", size)
    else:
        pdf.set_font("Helvetica", style, size)


def generate_grievance_pdf(ticket: TicketOut) -> bytes:
    """Generate a formal bilingual official grievance/RTI petition PDF."""
    pdf, registered = _init_pdf()

    # Header Banner
    pdf.set_fill_color(15, 23, 42)
    pdf.rect(0, 0, 210, 32, style="F")
    pdf.set_text_color(255, 255, 255)
    _safe_set_font(pdf, registered, "NotoSans", 16, "B")
    pdf.set_xy(14, 9)
    pdf.cell(0, 8, f"JANVAANI - OFFICIAL CIVIC PETITION ({ticket.tracking_id})", new_x="LMARGIN", new_y="NEXT")
    _safe_set_font(pdf, registered, "NotoSans", 10)
    pdf.set_x(14)
    pdf.cell(0, 6, "Voice-First Public Grievance & Welfare OS | Statutory Fee: Rs 0 (Free Public Service)", new_x="LMARGIN", new_y="NEXT")

    pdf.set_text_color(15, 23, 42)
    pdf.set_xy(pdf.l_margin, 40)

    # Metadata Grid
    rows = [
        ("Tracking ID", ticket.tracking_id),
        ("Department", f"{ticket.department} ({ticket.category})"),
        ("Location", f"{ticket.ward} - {ticket.landmark or 'N/A'}"),
        ("Urgency & Status", f"{ticket.urgency} | {ticket.status} (Cluster Reports: {ticket.cluster_count})"),
        ("SLA Deadline", ticket.sla_deadline[:19].replace("T", " ") + " UTC"),
        ("Assigned Desk", ticket.assigned_officer or "Ward Nodal Desk"),
    ]
    for label, val in rows:
        _safe_set_font(pdf, registered, "NotoSans", 10, "B")
        pdf.cell(48, 7, f"{label}:", border=0)
        _safe_set_font(pdf, registered, "NotoSans", 10)
        pdf.multi_cell(pdf.epw - 48, 7, val, new_x="LMARGIN", new_y="NEXT")

    pdf.ln(4)
    _safe_set_font(pdf, registered, "NotoSans", 11, "B")
    pdf.cell(0, 8, "Formal English Grievance Statement:", new_x="LMARGIN", new_y="NEXT")
    _safe_set_font(pdf, registered, "NotoSans", 10)
    pdf.multi_cell(0, 6, ticket.english_translation)

    pdf.ln(4)
    _safe_set_font(pdf, registered, "NotoSans", 11, "B")
    pdf.cell(0, 8, f"Original Citizen Voice Statement ({ticket.detected_language.upper()}):", new_x="LMARGIN", new_y="NEXT")

    fam, script, lang = _pick_script_font(ticket.cleaned_transcript)
    _safe_set_font(pdf, registered, fam, 11)
    try:
        pdf.set_text_shaping(use_shaping_engine=True, script=script, language=lang)
    except Exception:
        pass
    pdf.multi_cell(0, 7, ticket.cleaned_transcript)

    # Reset shaping to Latin for footer
    try:
        pdf.set_text_shaping(use_shaping_engine=True, script="latn", language="eng")
    except Exception:
        pass

    pdf.ln(6)
    pdf.set_fill_color(240, 253, 244)
    _safe_set_font(pdf, registered, "NotoSans", 9)
    pdf.multi_cell(
        0,
        6,
        "ANTI-PAPER-CLOSURE & ANTI-BRIBE NOTICE: This grievance cannot be closed without citizen voice "
        "verification or 3-neighbor ward audit. Official government filing fee is Rs 0. Report any bribe "
        "demand anonymously on JanVaani.",
        fill=True,
    )

    return bytes(pdf.output())


def generate_npci_correction_pdf(
    citizen_name: str = "Citizen",
    ward: str = "Ward 14",
    issue_summary: str = "Aadhaar-ABPS-NPCI Bank Seeding Mismatch",
) -> bytes:
    """Generate a pre-filled NPCI Mapper & Aadhaar e-KYC Correction Request PDF."""
    pdf, registered = _init_pdf()
    _safe_set_font(pdf, registered, "NotoSans", 14, "B")
    pdf.cell(0, 10, "NPCI BANK MAPPER & AADHAAR ABPS SEEDING REQUEST", new_x="LMARGIN", new_y="NEXT")
    _safe_set_font(pdf, registered, "NotoSans", 10)
    pdf.multi_cell(
        0,
        6,
        f"Applicant: {citizen_name}\nWard / Block: {ward}\nDiagnostic: {issue_summary}\n"
        "Requested Action: Verify Aadhaar demographic spelling against MGNREGA Job Card, "
        "re-seed primary bank account in NPCI Mapper, and enable Iris/Face-Auth fallback if "
        "fingerprint biometric fails.\nStatutory Fee: Rs 0.",
    )
    return bytes(pdf.output())
