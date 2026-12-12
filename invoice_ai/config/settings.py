"""Load local application settings. No cloud endpoints or API keys are used."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator


def project_root() -> Path:
    """Return the repository root (parent of the invoice_ai package)."""
    return Path(__file__).resolve().parents[2]


class Settings(BaseModel):
    """Runtime settings for local invoice processing."""

    ollama_url: str = Field(default="http://localhost:11434")
    ollama_model: str = Field(default="qwen3:8b")
    validation_tolerance: float = Field(default=0.01, ge=0.0)
    ocr_enabled: bool = Field(default=True)
    min_digital_text_chars: int = Field(default=80, ge=1)
    max_llm_text_chars: int = Field(default=24_000, ge=1_000)
    output_directory: Path | None = None
    input_directory: Path | None = None

    @field_validator("ollama_url")
    @classmethod
    def _strip_trailing_slash(cls, value: str) -> str:
        return value.rstrip("/")

    @field_validator("output_directory", "input_directory", mode="before")
    @classmethod
    def _empty_path_to_none(cls, value: Any) -> Any:
        if value is None or value == "":
            return None
        return value

    @property
    def root(self) -> Path:
        return project_root()

    @property
    def resolved_input_directory(self) -> Path:
        if self.input_directory is not None:
            return Path(self.input_directory).expanduser().resolve()
        return (self.root / "input").resolve()

    @property
    def resolved_output_directory(self) -> Path:
        if self.output_directory is not None:
            return Path(self.output_directory).expanduser().resolve()
        return (self.root / "output").resolve()

    @property
    def logs_directory(self) -> Path:
        return (self.root / "logs").resolve()

    def ensure_directories(self) -> None:
        self.resolved_input_directory.mkdir(parents=True, exist_ok=True)
        self.resolved_output_directory.mkdir(parents=True, exist_ok=True)
        self.logs_directory.mkdir(parents=True, exist_ok=True)


def _load_json_file(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Settings file must contain a JSON object: {path}")
    return data


def _load_env_overrides() -> dict[str, Any]:
    mapping: dict[str, str] = {
        "INVOICE_AI_OLLAMA_URL": "ollama_url",
        "INVOICE_AI_OLLAMA_MODEL": "ollama_model",
        "INVOICE_AI_VALIDATION_TOLERANCE": "validation_tolerance",
        "INVOICE_AI_OCR_ENABLED": "ocr_enabled",
        "INVOICE_AI_OUTPUT_DIRECTORY": "output_directory",
        "INVOICE_AI_INPUT_DIRECTORY": "input_directory",
        "INVOICE_AI_MIN_DIGITAL_TEXT_CHARS": "min_digital_text_chars",
        "INVOICE_AI_MAX_LLM_TEXT_CHARS": "max_llm_text_chars",
    }
    overrides: dict[str, Any] = {}
    for env_name, field_name in mapping.items():
        raw = os.environ.get(env_name)
        if raw is None or raw == "":
            continue
        if field_name == "ocr_enabled":
            overrides[field_name] = raw.strip().lower() in {"1", "true", "yes", "on"}
        elif field_name in {"validation_tolerance"}:
            overrides[field_name] = float(raw)
        elif field_name in {"min_digital_text_chars", "max_llm_text_chars"}:
            overrides[field_name] = int(raw)
        else:
            overrides[field_name] = raw
    return overrides


def load_settings(settings_path: Path | None = None) -> Settings:
    """Load settings from optional JSON, then environment variable overrides."""
    path = settings_path or (project_root() / "settings.json")
    data = _load_json_file(path)
    data.update(_load_env_overrides())
    settings = Settings.model_validate(data)
    settings.ensure_directories()
    return settings


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return load_settings()


def clear_settings_cache() -> None:
    get_settings.cache_clear()
