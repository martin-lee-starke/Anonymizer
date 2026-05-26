import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.api.v1.redact import router as api_router
from app.ui.routes import router as ui_router
from app.core.pipeline import build_analyzer

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s – %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
    title="PII Redaction Service",
    description="Anonymisiert personenbezogene Daten in PDF- und TXT-Dokumenten.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost", "http://localhost:8000", "http://127.0.0.1:8000"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

app.include_router(api_router, prefix="/api/v1", tags=["API"])
app.include_router(ui_router, prefix="/ui", tags=["UI"])


@app.on_event("startup")
async def startup():
    logger.info("Loading Presidio analyzer and anonymizer …")
    analyzer, ollama_active = build_analyzer()
    app.state.analyzer = analyzer
    app.state.models_loaded = True
    app.state.ollama_active = ollama_active
    logger.info("Ready. Ollama recognizer active: %s", ollama_active)


@app.get("/", include_in_schema=False)
async def root():
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/ui")
