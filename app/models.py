from pydantic import BaseModel, Field


class SpanInfo(BaseModel):
    entity_type: str
    start: int
    end: int
    score: float
    original_text: str
    placeholder: str


class Stats(BaseModel):
    total_spans: int
    by_type: dict[str, int]


class RedactResponse(BaseModel):
    filename: str
    anonymized_text: str
    stats: Stats
    spans: list[SpanInfo] | None = None


class RedactTextRequest(BaseModel):
    text: str = Field(..., min_length=1)
    lang: str = Field(default="de", pattern=r"^[a-z]{2}$")
    include_spans: bool = False


class HealthResponse(BaseModel):
    status: str
    ollama: str
    models_loaded: bool
