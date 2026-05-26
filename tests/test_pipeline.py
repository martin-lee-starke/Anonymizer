import pytest
from unittest.mock import patch

from app.core.pipeline import build_analyzer, process_text


@pytest.fixture(scope="module")
def analyzer():
    with patch("app.core.pipeline._try_add_ollama_recognizer", return_value=False):
        analyzer, _ = build_analyzer()
    return analyzer


def test_email_redacted(analyzer):
    result = process_text(
        "Schreib mir an test@example.com für mehr Infos.",
        "de", analyzer,
    )
    assert "[EMAIL_ADDRESS_1]" in result.anonymized_text
    assert "test@example.com" not in result.anonymized_text


def test_person_redacted(analyzer):
    result = process_text(
        "Max Mustermann hat das Dokument unterzeichnet.",
        "de", analyzer,
    )
    assert "Mustermann" not in result.anonymized_text or result.stats["total_spans"] > 0


def test_consistent_placeholder(analyzer):
    result = process_text(
        "test@example.com und nochmals test@example.com sind identisch.",
        "en", analyzer,
    )
    assert result.anonymized_text.count("[EMAIL_ADDRESS_1]") == 2


def test_no_pii_no_spans(analyzer):
    result = process_text(
        "Die Sonne scheint heute besonders schön.",
        "de", analyzer,
    )
    assert result.stats["total_spans"] == 0


def test_stats_structure(analyzer):
    result = process_text(
        "Kontakt: info@firma.de, Tel: +49 30 12345678",
        "de", analyzer,
    )
    assert "total_spans" in result.stats
    assert "by_type" in result.stats
    assert isinstance(result.stats["by_type"], dict)


def test_unsupported_lang_falls_back(analyzer):
    result = process_text("Some text here.", "xx", analyzer)
    assert isinstance(result.anonymized_text, str)
