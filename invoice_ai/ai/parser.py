"""Parse and repair JSON returned by a local LLM."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from invoice_ai.models.invoice import ExtractedInvoice

logger = logging.getLogger(__name__)

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)


class JsonParseError(ValueError):
    """Raised when model output cannot be converted into invoice JSON."""


def strip_reasoning(text: str) -> str:
    cleaned = _THINK_RE.sub("", text)
    return cleaned.strip()


def extract_json_text(text: str) -> str:
    """Return the most likely JSON object substring from noisy model output."""
    cleaned = strip_reasoning(text)
    fenced = _FENCE_RE.search(cleaned)
    if fenced:
        cleaned = fenced.group(1).strip()

    if cleaned.startswith("{") and cleaned.endswith("}"):
        return cleaned

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return cleaned[start : end + 1]

    raise JsonParseError("No JSON object found in model output")


def parse_json_object(text: str) -> dict[str, Any]:
    logger.info("JSON parsing: %s character(s)", len(text))
    candidate = extract_json_text(text)
    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError as exc:
        repaired = _strip_trailing_commas(candidate)
        try:
            parsed = json.loads(repaired)
        except json.JSONDecodeError as retry_exc:
            raise JsonParseError(f"Invalid JSON: {retry_exc}") from exc

    if not isinstance(parsed, dict):
        raise JsonParseError("JSON root must be an object")
    return parsed


def parse_extracted_invoice(text: str) -> ExtractedInvoice:
    data = parse_json_object(text)
    return ExtractedInvoice.model_validate(data)


def _strip_trailing_commas(text: str) -> str:
    return re.sub(r",(\s*[}\]])", r"\1", text)
