"""Python invoice validation tests. No LLM is used."""

from __future__ import annotations

from invoice_ai.models.invoice import ExtractedInvoice, ValidationStatus
from invoice_ai.validation.invoice_validator import error_invoice, validate_invoice


def _extracted(**overrides: object) -> ExtractedInvoice:
    data: dict[str, object] = {
        "vendor_name": "ABC Supply",
        "invoice_number": "INV-1023",
        "invoice_date": "2026-09-28",
        "currency": "USD",
        "line_items": [
            {"description": "Product A", "quantity": 10, "unit_price": 15.0, "line_total": 150.0}
        ],
        "subtotal": 150.0,
        "tax": 12.0,
        "shipping": 0.0,
        "invoice_total": 162.0,
    }
    data.update(overrides)
    return ExtractedInvoice.model_validate(data)


def test_line_item_calculation_matches() -> None:
    invoice = validate_invoice(_extracted(), tolerance=0.01, source_file="ok.pdf")
    assert invoice.validation_status == ValidationStatus.OK
    assert invoice.calculated_total == 162.0
    assert invoice.difference == 0.0
    assert invoice.error_message is None


def test_line_item_arithmetic_mismatch_is_review() -> None:
    extracted = _extracted(
        line_items=[{"description": "Product A", "quantity": 10, "unit_price": 15.0, "line_total": 140.0}],
        subtotal=140.0,
        invoice_total=152.0,
    )
    invoice = validate_invoice(extracted, tolerance=0.01, source_file="mismatch.pdf")
    assert invoice.validation_status == ValidationStatus.REVIEW
    assert invoice.error_message is not None
    assert "arithmetic mismatch" in invoice.error_message


def test_total_mismatch_is_review() -> None:
    extracted = _extracted(invoice_total=200.0)
    invoice = validate_invoice(extracted, tolerance=0.01, source_file="total.pdf")
    assert invoice.validation_status == ValidationStatus.REVIEW
    assert invoice.calculated_total == 162.0
    assert invoice.difference == -38.0
    assert "Total mismatch" in (invoice.error_message or "")


def test_missing_fields_are_review_not_error() -> None:
    extracted = _extracted(vendor_name=None, invoice_number=None, invoice_total=None)
    invoice = validate_invoice(extracted, tolerance=0.01, source_file="missing.pdf")
    assert invoice.validation_status == ValidationStatus.REVIEW
    assert "Missing vendor name" in (invoice.error_message or "")
    assert "Missing invoice number" in (invoice.error_message or "")
    assert "Missing invoice total" in (invoice.error_message or "")


def test_error_invoice_status() -> None:
    invoice = error_invoice("broken.pdf", "LLM extraction failed")
    assert invoice.validation_status == ValidationStatus.ERROR
    assert invoice.error_message == "LLM extraction failed"
