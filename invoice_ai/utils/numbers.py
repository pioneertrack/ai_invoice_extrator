"""Helpers for coercing invoice numbers without inventing values."""

from __future__ import annotations

import math
import re
from typing import Any


_CURRENCY_PREFIX = re.compile(r"^[\s$€£¥₹]+")
_CURRENCY_SUFFIX = re.compile(r"[\s$€£¥₹]+$")
_NON_NUMERIC = re.compile(r"[^0-9eE+\-\.]")


def parse_optional_number(value: Any) -> float | None:
    """Convert a model/LLM value to float, or None if missing/invalid."""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        if not math.isfinite(number):
            return None
        return number

    text = str(value).strip()
    if text == "" or text.lower() in {"null", "none", "n/a", "na", "-", "—"}:
        return None

    text = _CURRENCY_PREFIX.sub("", text)
    text = _CURRENCY_SUFFIX.sub("", text)
    text = text.replace(",", "").replace(" ", "")
    if _NON_NUMERIC.search(text):
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    if not math.isfinite(number):
        return None
    return number


def round_money(value: float) -> float:
    return round(value, 2)


def nearly_equal(left: float, right: float, tolerance: float) -> bool:
    return abs(left - right) <= tolerance + 1e-9
