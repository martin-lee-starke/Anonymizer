import io
from pathlib import Path


SUPPORTED_EXTENSIONS = {".pdf", ".txt"}


def extract_text(content: bytes, filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: '{ext}'. Supported: PDF, TXT")
    if ext == ".pdf":
        return _read_pdf(content)
    return _read_txt(content)


def _read_pdf(content: bytes) -> str:
    import fitz  # PyMuPDF

    doc = fitz.open(stream=io.BytesIO(content), filetype="pdf")
    pages = [page.get_text() for page in doc]
    doc.close()
    return "\n".join(pages)


def _read_txt(content: bytes) -> str:
    for encoding in ("utf-8", "windows-1252", "latin-1"):
        try:
            return content.decode(encoding)
        except (UnicodeDecodeError, ValueError):
            continue
    raise ValueError("Could not decode text file with any supported encoding")
