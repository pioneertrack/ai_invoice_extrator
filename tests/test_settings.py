"""Phase 1 tests: configuration loading."""

from __future__ import annotations

import json
from pathlib import Path

from invoice_ai.config.settings import Settings, load_settings


def test_default_settings() -> None:
    settings = Settings()
    assert settings.ollama_url == "http://localhost:11434"
    assert settings.ollama_model == "qwen3:8b"
    assert settings.validation_tolerance == 0.01
    assert settings.ocr_enabled is True


def test_load_settings_from_json(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps(
            {
                "ollama_url": "http://localhost:11434/",
                "ollama_model": "qwen3:8b",
                "validation_tolerance": 0.05,
                "ocr_enabled": False,
            }
        ),
        encoding="utf-8",
    )
    settings = load_settings(path)
    assert settings.ollama_url == "http://localhost:11434"
    assert settings.validation_tolerance == 0.05
    assert settings.ocr_enabled is False


def test_env_overrides_json(tmp_path: Path, monkeypatch: object) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"ollama_model": "qwen3:8b"}), encoding="utf-8")
    monkeypatch.setenv("INVOICE_AI_OLLAMA_MODEL", "qwen3:14b")  # type: ignore[attr-defined]
    monkeypatch.setenv("INVOICE_AI_OCR_ENABLED", "false")  # type: ignore[attr-defined]
    settings = load_settings(path)
    assert settings.ollama_model == "qwen3:14b"
    assert settings.ocr_enabled is False


def test_default_directories_exist_under_project_root() -> None:
    settings = Settings()
    assert settings.resolved_input_directory.name == "input"
    assert settings.resolved_output_directory.name == "output"
    assert settings.logs_directory.name == "logs"
