"""Structured invoice data extracted from a PDF."""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from invoice_ai.utils.numbers import parse_optional_number


class ValidationStatus(str, Enum):
    OK = "OK"
    REVIEW = "REVIEW"
    ERROR = "ERROR"


def _empty_to_none(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


class LineItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    description: str = ""
    quantity: Optional[float] = None
    unit_price: Optional[float] = None
    line_total: Optional[float] = None

    @field_validator("description", mode="before")
    @classmethod
    def _description(cls, value: Any) -> str:
        if value is None:
            return ""
        return str(value).strip()

    @field_validator("quantity", "unit_price", "line_total", mode="before")
    @classmethod
    def _numbers(cls, value: Any) -> float | None:
        return parse_optional_number(value)


class ExtractedInvoice(BaseModel):
    """Fields the local LLM is allowed to populate. Validation totals are added in Python."""

    model_config = ConfigDict(extra="ignore")

    vendor_name: Optional[str] = None
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    currency: Optional[str] = None
    line_items: list[LineItem] = Field(default_factory=list)
    subtotal: Optional[float] = None
    tax: Optional[float] = None
    shipping: Optional[float] = None
    invoice_total: Optional[float] = None

    @field_validator("vendor_name", "invoice_number", "invoice_date", "currency", mode="before")
    @classmethod
    def _optional_text(cls, value: Any) -> str | None:
        value = _empty_to_none(value)
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @field_validator("line_items", mode="before")
    @classmethod
    def _line_items(cls, value: Any) -> Any:
        if value is None:
            return []
        return value

    @field_validator("subtotal", "tax", "shipping", "invoice_total", mode="before")
    @classmethod
    def _amounts(cls, value: Any) -> float | None:
        return parse_optional_number(value)


class Invoice(ExtractedInvoice):
    calculated_total: Optional[float] = None
    difference: Optional[float] = None
    validation_status: ValidationStatus = ValidationStatus.REVIEW
    extraction_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    error_message: Optional[str] = None
    source_file: Optional[str] = None
