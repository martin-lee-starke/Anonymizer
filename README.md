# PII Redaction Service

Dockerisierter Service zur Anonymisierung personenbezogener Daten (PII) in PDF- und TXT-Dokumenten. Vollständig offline, kein Cloud-Kontakt.

## Features

- PDF- und TXT-Verarbeitung (Encoding-Fallback: UTF-8 → Windows-1252 → Latin-1)
- Presidio mit spaCy (Deutsch + Englisch) + Custom-Recognizer (Steuernummer, Personalausweis, KFZ-Kennzeichen)
- Optional: LLM-gestützte Erkennung via Ollama (`qwen3:30b`)
- Konsistente Platzhalter: gleicher Originaltext → gleicher Platzhalter (`[PERSON_1]`, `[EMAIL_1]` …)
- Web-UI (Browser-Upload) + REST-API

## Quickstart

```bash
docker compose up --build
```

Modell beim ersten Start laden (dauert je nach Verbindung):

```bash
docker exec pii-redact-ollama-1 ollama pull qwen3:30b
```

Dann:
- **Web-UI:** http://localhost:8000/ui
- **API-Docs:** http://localhost:8000/docs
- **Health:** http://localhost:8000/api/v1/health

## API

### Datei anonymisieren

```bash
curl -X POST http://localhost:8000/api/v1/redact \
  -F "file=@dokument.pdf" \
  -F "lang=de"
```

### Text anonymisieren

```bash
curl -X POST http://localhost:8000/api/v1/redact/text \
  -H "Content-Type: application/json" \
  -d '{"text": "Max Mustermann, max@example.de", "lang": "de"}'
```

### Response-Format

```json
{
  "filename": "dokument_redacted.txt",
  "anonymized_text": "...",
  "stats": {
    "total_spans": 5,
    "by_type": {"PERSON": 2, "EMAIL_ADDRESS": 1, "PHONE_NUMBER": 2}
  },
  "spans": null
}
```

Spans mitliefern: `include_spans=true` (Datei-Upload) oder `"include_spans": true` (JSON).

## Konfiguration (Env-Vars)

| Variable | Default | Beschreibung |
|---|---|---|
| `OLLAMA_URL` | `http://ollama:11434` | Ollama-Endpoint |
| `OLLAMA_MODEL` | `qwen3:30b` | LLM-Modell |
| `PRESIDIO_SCORE_THRESHOLD` | `0.6` | Mindest-Konfidenz für Erkennungen |
| `SUPPORTED_LANGUAGES` | `de,en` | Komma-getrennte Sprachliste |
| `MAX_FILE_SIZE_MB` | `20` | Maximale Upload-Größe |

## Tests

```bash
pip install -r requirements.txt
pytest tests/ -v
```

Tests mocken Ollama – keine laufende Ollama-Instanz nötig.

## Architektur

```
Client
  └─► FastAPI (Port 8000)
        ├─ /ui          → Jinja2-Templates (Upload + Ergebnis)
        └─ /api/v1
             ├─ POST /redact       → Datei-Upload
             ├─ POST /redact/text  → JSON-Text
             └─ GET  /health       → Status

FastAPI intern:
  readers.py   → Text aus PDF/TXT extrahieren
  pipeline.py  → Presidio Analyzer + Anonymizer
                 ├─ spaCy de_core_news_lg / en_core_web_sm
                 ├─ Custom DE-Recognizer (Steuernummer, Ausweis, KFZ)
                 └─ OllamaLangExtractRecognizer (optional, graceful fallback)
```
