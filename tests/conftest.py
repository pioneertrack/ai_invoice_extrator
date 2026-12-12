"""Shared pytest fixtures. PDF samples are generated locally; no external services."""

from __future__ import annotations

from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_invoice_text() -> str:
    return (FIXTURES / "sample_invoice.txt").read_text(encoding="utf-8")


@pytest.fixture
def sample_llm_json() -> str:
    return (FIXTURES / "sample_llm_json.json").read_text(encoding="utf-8")
