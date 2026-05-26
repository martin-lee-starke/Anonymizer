import io
import pytest
import fitz
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.core.pipeline import build_analyzer


@pytest.fixture(scope="module")
def client():
    with patch("app.core.pipeline._try_add_ollama_recognizer", return_value=False):
        analyzer, _ = build_analyzer()

    app.state.analyzer = analyzer
    app.state.models_loaded = True
    app.state.ollama_active = False

    with TestClient(app) as c:
        yield c


def _pdf_bytes(text: str = "Max Mustermann, test@example.com") -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 100), text)
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    return buf.getvalue()


# --- File upload endpoint ---

def test_upload_txt(client):
    content = "Hallo, ich bin Klaus Müller. Meine E-Mail: k.mueller@example.de".encode()
    resp = client.post(
        "/api/v1/redact",
        files={"file": ("brief.txt", content, "text/plain")},
        data={"lang": "de"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "anonymized_text" in body
    assert "k.mueller@example.de" not in body["anonymized_text"]
    assert body["filename"] == "brief_redacted.txt"


def test_upload_pdf(client):
    resp = client.post(
        "/api/v1/redact",
        files={"file": ("doc.pdf", _pdf_bytes(), "application/pdf")},
        data={"lang": "de"},
    )
    assert resp.status_code == 200
    assert "anonymized_text" in resp.json()


def test_upload_unsupported_format(client):
    resp = client.post(
        "/api/v1/redact",
        files={"file": ("report.docx", b"PK\x03\x04fake", "application/octet-stream")},
        data={"lang": "de"},
    )
    assert resp.status_code == 422


def test_upload_include_spans(client):
    content = "E-Mail: spans@example.com".encode()
    resp = client.post(
        "/api/v1/redact",
        files={"file": ("test.txt", content, "text/plain")},
        data={"lang": "en", "include_spans": "true"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["spans"] is not None
    assert isinstance(body["spans"], list)


# --- Text endpoint ---

def test_redact_text_json(client):
    resp = client.post(
        "/api/v1/redact/text",
        json={"text": "Meine E-Mail ist json@example.com", "lang": "en"},
    )
    assert resp.status_code == 200
    assert "json@example.com" not in resp.json()["anonymized_text"]


# --- Health endpoint ---

def test_health_reachable(client):
    with patch("app.api.v1.redact.httpx.AsyncClient") as mock_client_cls:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_instance = AsyncMock()
        mock_instance.get = AsyncMock(return_value=mock_resp)
        mock_instance.__aenter__ = AsyncMock(return_value=mock_instance)
        mock_instance.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_instance

        resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["ollama"] == "reachable"
    assert body["models_loaded"] is True


def test_health_unreachable(client):
    with patch("app.api.v1.redact.httpx.AsyncClient") as mock_client_cls:
        mock_instance = AsyncMock()
        mock_instance.get = AsyncMock(side_effect=Exception("connection refused"))
        mock_instance.__aenter__ = AsyncMock(return_value=mock_instance)
        mock_instance.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_instance

        resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json()["ollama"] == "unreachable"
