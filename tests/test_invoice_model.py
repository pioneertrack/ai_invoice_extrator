"""Pydantic invoice model tests."""

from __future__ import annotations

from invoice_ai.models.invoice import ExtractedInvoice, LineItem


def test_pydantic_accepts_valid_invoice() -> None:
    invoice = ExtractedInvoice.model_validate(
        {
            "vendor_name": "ABC Supply",
            "invoice_number": "INV-1023",
            "invoice_date": "2026-09-28",
            "currency": "USD",
            "line_items": [
                {"description": "Product A", "quantity": 10, "unit_price": 15, "line_total": 150}
            ],
            "subtotal": 150,
            "tax": 12,
            "shipping": 0,
            "invoice_total": 162,
        }
    )
    assert invoice.vendor_name == "ABC Supply"
    assert invoice.line_items[0].quantity == 10


def test_empty_strings_become_none() -> None:
    invoice = ExtractedInvoice.model_validate(
        {"vendor_name": "  ", "invoice_number": "", "invoice_total": ""}
    )
    assert invoice.vendor_name is None
    assert invoice.invoice_number is None
    assert invoice.invoice_total is None


def test_currency_strings_are_coerced() -> None:
    item = LineItem.model_validate(
        {"description": "Widget", "quantity": "10", "unit_price": "$15.00", "line_total": "1,150.50"}
    )
    assert item.quantity == 10
    assert item.unit_price == 15
    assert item.line_total == 1150.5


def test_invalid_numbers_become_none() -> None:
    invoice = ExtractedInvoice.model_validate({"invoice_total": "N/A", "line_items": None})
    assert invoice.invoice_total is None
    assert invoice.line_items == []


def test_extra_llm_keys_are_ignored() -> None:
    invoice = ExtractedInvoice.model_validate(
        {"vendor_name": "Acme", "validation_status": "OK", "notes": "ignore me"}
    )
    assert invoice.vendor_name == "Acme"
    assert not hasattr(invoice, "notes")
