import io
import pytest
import fitz

from app.core.readers import extract_text


def _make_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 100), text)
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    return buf.getvalue()


def test_txt_utf8():
    content = "Hallo Welt".encode("utf-8")
    assert extract_text(content, "test.txt") == "Hallo Welt"


def test_txt_windows1252_fallback():
    content = "Grüße".encode("windows-1252")
    result = extract_text(content, "test.txt")
    assert "Gr" in result


def test_txt_latin1_fallback():
    content = "caf\xe9".encode("latin-1")
    result = extract_text(content, "umlauts.txt")
    assert result


def test_pdf_extract():
    pdf_bytes = _make_pdf("Max Mustermann wohnt in Berlin.")
    result = extract_text(pdf_bytes, "test.pdf")
    assert "Mustermann" in result


def test_pdf_empty():
    doc = fitz.open()
    doc.new_page()
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    result = extract_text(buf.getvalue(), "empty.pdf")
    assert result.strip() == "" or result == "\n"


def test_unsupported_extension():
    with pytest.raises(ValueError, match="Unsupported file type"):
        extract_text(b"data", "document.docx")
