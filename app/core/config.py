from pydantic_settings import BaseSettings
from pydantic import field_validator


class Settings(BaseSettings):
    ollama_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "qwen3:30b"
    presidio_score_threshold: float = 0.6
    supported_languages: list[str] = ["de", "en"]
    max_file_size_mb: int = 20

    @field_validator("supported_languages", mode="before")
    @classmethod
    def parse_languages(cls, v):
        if isinstance(v, str):
            return [lang.strip() for lang in v.split(",")]
        return v

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
