import httpx
from fastapi import APIRouter, HTTPException, Request, UploadFile, Form, status

from app.core.config import settings
from app.core.pipeline import process_text
from app.core.readers import extract_text
from app.models import HealthResponse, RedactResponse, RedactTextRequest, SpanInfo, Stats

router = APIRouter()


def _build_response(result, filename: str, include_spans: bool) -> RedactResponse:
    spans = (
        [SpanInfo(**vars(s)) for s in result.spans] if include_spans else None
    )
    return RedactResponse(
        filename=filename,
        anonymized_text=result.anonymized_text,
        stats=Stats(**result.stats),
        spans=spans,
    )


@router.post("/redact", response_model=RedactResponse)
async def redact_file(
    request: Request,
    file: UploadFile,
    lang: str = Form(default="de"),
    include_spans: bool = Form(default=False),
):
    max_bytes = settings.max_file_size_mb * 1024 * 1024
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.max_file_size_mb} MB limit",
        )

    try:
        text = extract_text(content, file.filename or "upload.txt")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    result = process_text(text, lang, request.app.state.analyzer)

    stem = (file.filename or "document").rsplit(".", 1)[0]
    return _build_response(result, f"{stem}_redacted.txt", include_spans)


@router.post("/redact/text", response_model=RedactResponse)
async def redact_text(request: Request, body: RedactTextRequest):
    result = process_text(body.text, body.lang, request.app.state.analyzer)
    return _build_response(result, "text_redacted.txt", body.include_spans)


@router.get("/health", response_model=HealthResponse)
async def health(request: Request):
    models_loaded = getattr(request.app.state, "models_loaded", False)
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{settings.ollama_url}/api/tags")
        ollama_status = "reachable" if resp.status_code == 200 else "unreachable"
    except Exception:
        ollama_status = "unreachable"
    return HealthResponse(status="ok", ollama=ollama_status, models_loaded=models_loaded)
