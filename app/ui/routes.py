from fastapi import APIRouter, Request, UploadFile, Form
from fastapi.responses import HTMLResponse, Response
from fastapi.templating import Jinja2Templates
from pathlib import Path

from app.core.config import settings
from app.core.pipeline import process_text
from app.core.readers import extract_text

templates = Jinja2Templates(directory=str(Path(__file__).parent.parent / "templates"))

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(request, "index.html", {
        "languages": settings.supported_languages,
        "max_file_size_mb": settings.max_file_size_mb,
    })


@router.post("/upload")
async def upload(
    request: Request,
    file: UploadFile,
    lang: str = Form(default="de"),
):
    error = None
    result_data = None

    max_bytes = settings.max_file_size_mb * 1024 * 1024
    content = await file.read(max_bytes + 1)

    if len(content) > max_bytes:
        error = f"Datei ist zu groß (max. {settings.max_file_size_mb} MB)"
    else:
        try:
            text = extract_text(content, file.filename or "upload.txt")
            result = process_text(text, lang, request.app.state.analyzer)
            stem = (file.filename or "document").rsplit(".", 1)[0]
            result_data = {
                "filename": f"{stem}_redacted.txt",
                "anonymized_text": result.anonymized_text,
                "stats": result.stats,
            }
        except ValueError as exc:
            error = str(exc)
        except Exception as exc:
            error = f"Verarbeitungsfehler: {exc}"

    if error:
        return templates.TemplateResponse(request, "index.html", {
            "languages": settings.supported_languages,
            "max_file_size_mb": settings.max_file_size_mb,
            "error": error,
        }, status_code=422)

    return templates.TemplateResponse(request, "result.html", result_data)


@router.post("/download")
async def download(filename: str = Form(...), text: str = Form(...)):
    return Response(
        content=text.encode("utf-8"),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
