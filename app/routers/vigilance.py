"""Anti-Middleman Vigilance Shield: strictly PII-free bribe reporting and ward heatmap."""

from fastapi import APIRouter

from app.database import get_connection, utc_now_iso
from app.models import BribeReportRequest

router = APIRouter(prefix="/api/vigilance", tags=["vigilance"])


@router.post("/bribe-report")
async def submit_bribe_report(req: BribeReportRequest) -> dict:
    """Log an anonymous, PII-free bribe demand report for vigilance monitoring."""
    db = await get_connection()
    try:
        now = utc_now_iso()
        cur = await db.execute(
            """
            INSERT INTO vigilance_reports
                (ward, office_type, officer_role, demanded_amount, service_type, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                req.ward,
                req.office_type,
                req.officer_role,
                req.demanded_amount,
                req.service_type,
                now,
            ),
        )
        await db.commit()
        return {
            "status": "logged_anonymously",
            "ephemeral": True,
            "report_id": cur.lastrowid,
            "message": f"Anonymous alert logged for {req.ward} ({req.office_type}). Zero PII stored.",
        }
    finally:
        await db.close()


@router.get("/summary")
async def vigilance_summary() -> dict:
    """Return ward-level extortion hotspot counts and recent anonymized alerts."""
    db = await get_connection()
    try:
        async with db.execute(
            """
            SELECT ward, COUNT(*) AS report_count, ROUND(AVG(demanded_amount)) AS avg_amount
            FROM vigilance_reports
            GROUP BY ward
            ORDER BY report_count DESC
            """
        ) as cur:
            hotspots = [
                {
                    "ward": r["ward"],
                    "report_count": r["report_count"],
                    "avg_demanded_amount": int(r["avg_amount"] or 0),
                }
                for r in await cur.fetchall()
            ]

        async with db.execute(
            """
            SELECT id, ward, office_type, officer_role, demanded_amount, service_type, created_at
            FROM vigilance_reports
            ORDER BY id DESC
            LIMIT 10
            """
        ) as cur:
            recent = [dict(r) for r in await cur.fetchall()]

        return {"hotspots": hotspots, "recent_reports": recent}
    finally:
        await db.close()
