"""JanVaani FastAPI application entrypoint."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import init_db
from app.routers.auth import router as auth_router
from app.routers.health import router as health_router
from app.routers.officer import router as officer_router
from app.routers.schemes import router as schemes_router
from app.routers.telephony import router as telephony_router
from app.routers.tickets import router as tickets_router
from app.routers.vigilance import router as vigilance_router
from app.routers.voice import router as voice_router

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite schema and demo seed data on startup."""
    await init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Voice-First Civic Services & Public Welfare OS for Bharat",
    lifespan=lifespan,
)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(voice_router)
app.include_router(tickets_router)
app.include_router(officer_router)
app.include_router(schemes_router)
app.include_router(telephony_router)
app.include_router(vigilance_router)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", response_class=HTMLResponse)
async def root() -> HTMLResponse:
    """Serve static/index.html when present, or a clean bootstrap page."""
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return HTMLResponse(content=index_file.read_text(encoding="utf-8"))
    return HTMLResponse(
        content=(
            "<html><body><h1>JanVaani API Running</h1>"
            "<p>Check <a href='/api/health'>/api/health</a> or <a href='/docs'>/docs</a>.</p>"
            "</body></html>"
        )
    )


@app.get("/officer", response_class=HTMLResponse)
async def officer_portal() -> HTMLResponse:
    """Serve the dedicated District Officer Portal page."""
    officer_file = STATIC_DIR / "officer.html"
    if officer_file.exists():
        return HTMLResponse(content=officer_file.read_text(encoding="utf-8"))
    return HTMLResponse(content="<html><body><h1>Officer Portal</h1></body></html>")


@app.get("/my-complaints", response_class=HTMLResponse)
async def my_complaints_portal() -> HTMLResponse:
    """Serve the dedicated Citizen My Complaints & Civic Credit page."""
    page_file = STATIC_DIR / "my_complaints.html"
    if page_file.exists():
        return HTMLResponse(content=page_file.read_text(encoding="utf-8"))
    return HTMLResponse(content="<html><body><h1>My Complaints</h1></body></html>")
