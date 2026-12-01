"""Health and provider readiness endpoint."""

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check(settings: Settings = Depends(get_settings)) -> dict:
    """Return service health and explicit provider configuration status."""
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "zero_key_mode": settings.zero_key_mode,
        "providers": settings.provider_status(),
    }
