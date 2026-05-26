import logging
from dataclasses import dataclass, field

from presidio_analyzer import AnalyzerEngine, PatternRecognizer, Pattern, RecognizerRegistry
from presidio_analyzer.nlp_engine import NlpEngineProvider

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class SpanInfo:
    entity_type: str
    start: int
    end: int
    score: float
    original_text: str
    placeholder: str


@dataclass
class RedactResult:
    anonymized_text: str
    spans: list[SpanInfo] = field(default_factory=list)
    stats: dict = field(default_factory=dict)


def _build_nlp_engine():
    provider = NlpEngineProvider(nlp_configuration={
        "nlp_engine_name": "spacy",
        "models": [
            {"lang_code": "de", "model_name": "de_core_news_lg"},
            {"lang_code": "en", "model_name": "en_core_web_sm"},
        ],
    })
    return provider.create_engine()


def _add_de_recognizers(registry: RecognizerRegistry) -> None:
    registry.add_recognizer(PatternRecognizer(
        supported_entity="DE_TAX_ID",
        supported_language="de",
        patterns=[Pattern("steuernummer", r"\d{2}/\d{3}/\d{5}", 0.7)],
        context=["steuernummer", "steuer-id", "steuernr"],
    ))
    registry.add_recognizer(PatternRecognizer(
        supported_entity="DE_ID_CARD",
        supported_language="de",
        patterns=[Pattern("personalausweis", r"[A-Z0-9]{9}", 0.6)],
        context=["ausweis", "personalausweis", "ausweisnummer"],
    ))
    registry.add_recognizer(PatternRecognizer(
        supported_entity="DE_LICENSE_PLATE",
        supported_language="de",
        patterns=[Pattern("kfz", r"[A-ZÄÖÜ]{1,3}-[A-Z]{1,2}\s?\d{1,4}[HE]?", 0.6)],
        context=["kennzeichen", "kfz", "fahrzeug"],
    ))


def _try_add_ollama_recognizer(registry: RecognizerRegistry) -> bool:
    try:
        from presidio_analyzer.predefined_recognizers import OllamaLangExtractRecognizer
        recognizer = OllamaLangExtractRecognizer(
            model_id=settings.ollama_model,
            model_url=settings.ollama_url,
        )
        registry.add_recognizer(recognizer)
        logger.info("OllamaLangExtractRecognizer loaded (model=%s)", settings.ollama_model)
        return True
    except Exception as exc:
        logger.warning("Ollama recognizer not available, using classical recognizers only: %s", exc)
        return False


def build_analyzer() -> tuple[AnalyzerEngine, bool]:
    nlp_engine = _build_nlp_engine()
    registry = RecognizerRegistry(supported_languages=settings.supported_languages)
    registry.load_predefined_recognizers(
        languages=settings.supported_languages,
        nlp_engine=nlp_engine,
    )
    _add_de_recognizers(registry)
    ollama_active = _try_add_ollama_recognizer(registry)
    analyzer = AnalyzerEngine(
        registry=registry,
        nlp_engine=nlp_engine,
        supported_languages=settings.supported_languages,
    )
    return analyzer, ollama_active


def process_text(
    text: str,
    lang: str,
    analyzer: AnalyzerEngine,
) -> RedactResult:
    if lang not in settings.supported_languages:
        lang = settings.supported_languages[0]

    analyzer_results = analyzer.analyze(
        text=text,
        language=lang,
        score_threshold=settings.presidio_score_threshold,
    )

    # Build consistent placeholder mapping: same original text → same placeholder
    entity_counters: dict[str, int] = {}
    text_to_placeholder: dict[str, str] = {}
    spans: list[SpanInfo] = []

    for result in sorted(analyzer_results, key=lambda r: r.start):
        original = text[result.start:result.end]
        key = f"{result.entity_type}:{original}"
        if key not in text_to_placeholder:
            entity_counters[result.entity_type] = entity_counters.get(result.entity_type, 0) + 1
            text_to_placeholder[key] = f"[{result.entity_type}_{entity_counters[result.entity_type]}]"
        placeholder = text_to_placeholder[key]
        spans.append(SpanInfo(
            entity_type=result.entity_type,
            start=result.start,
            end=result.end,
            score=result.score,
            original_text=original,
            placeholder=placeholder,
        ))

    # Apply replacements from end to start to preserve offsets
    anonymized = text
    for span in sorted(spans, key=lambda s: s.start, reverse=True):
        anonymized = anonymized[:span.start] + span.placeholder + anonymized[span.end:]

    by_type: dict[str, int] = {}
    for span in spans:
        by_type[span.entity_type] = by_type.get(span.entity_type, 0) + 1

    return RedactResult(
        anonymized_text=anonymized,
        spans=spans,
        stats={"total_spans": len(spans), "by_type": by_type},
    )
