"""Validate invoice arithmetic in Python. The LLM is never trusted for totals."""

from __future__ import annotations

import logging

from invoice_ai.models.invoice import ExtractedInvoice, Invoice, ValidationStatus
from invoice_ai.utils.numbers import nearly_equal, round_money

logger = logging.getLogger(__name__)


def error_invoice(source_file: str, message: str) -> Invoice:
    return Invoice(
        source_file=source_file,
        validation_status=ValidationStatus.ERROR,
        error_message=message,
        extraction_confidence=0.0,
    )


def validate_invoice(
    extracted: ExtractedInvoice,
    *,
    tolerance: float,
    source_file: str,
    extra_issues: list[str] | None = None,
) -> Invoice:
    """Check line-item math and totals. Missing fields are REVIEW, not automatic rejection."""
    logger.info("Validation: %s (tolerance=%s)", source_file, tolerance)
    issues = [item for item in (extra_issues or []) if item]
    invoice = Invoice(
        **extracted.model_dump(),
        source_file=source_file,
        validation_status=ValidationStatus.REVIEW,
    )

    for index, item in enumerate(invoice.line_items, start=1):
        if not item.description.strip():
            issues.append(f"Line {index} is missing a description")
        if item.quantity is not None and item.unit_price is not None and item.line_total is not None:
            expected = round_money(item.quantity * item.unit_price)
            if not nearly_equal(expected, item.line_total, tolerance):
                issues.append(
                    f"Line {index} arithmetic mismatch: "
                    f"{item.quantity} × {item.unit_price} = {expected}, extracted {item.line_total}"
                )
        elif item.quantity is not None and item.unit_price is not None and item.line_total is None:
            issues.append(f"Line {index} is missing a line total")

    line_totals = [item.line_total for item in invoice.line_items if item.line_total is not None]
    line_sum = round_money(sum(line_totals)) if line_totals else None

    if invoice.subtotal is not None and line_sum is not None:
        if not nearly_equal(invoice.subtotal, line_sum, tolerance):
            issues.append(
                f"Subtotal {invoice.subtotal} does not match line item sum {line_sum}"
            )

    base = invoice.subtotal if invoice.subtotal is not None else line_sum
    if base is not None:
        calculated = base
        if invoice.tax is not None:
            calculated += invoice.tax
        if invoice.shipping is not None:
            calculated += invoice.shipping
        invoice.calculated_total = round_money(calculated)
    else:
        invoice.calculated_total = None

    if invoice.calculated_total is not None and invoice.invoice_total is not None:
        invoice.difference = round_money(invoice.calculated_total - invoice.invoice_total)
        if not nearly_equal(invoice.calculated_total, invoice.invoice_total, tolerance):
            issues.append(
                f"Total mismatch: calculated {invoice.calculated_total} vs invoice {invoice.invoice_total}"
            )
    else:
        invoice.difference = None
        if invoice.invoice_total is None:
            issues.append("Missing invoice total")
        elif invoice.calculated_total is None:
            issues.append("Could not calculate a verification total")

    for label, value in (
        ("vendor name", invoice.vendor_name),
        ("invoice number", invoice.invoice_number),
        ("invoice date", invoice.invoice_date),
    ):
        if value is None or not str(value).strip():
            issues.append(f"Missing {label}")

    if not invoice.line_items:
        issues.append("No line items extracted")

    if issues:
        invoice.validation_status = ValidationStatus.REVIEW
        invoice.error_message = "; ".join(issues)
        invoice.extraction_confidence = 0.55
        logger.info("Validation REVIEW: %s (%s issue(s))", source_file, len(issues))
    else:
        invoice.validation_status = ValidationStatus.OK
        invoice.error_message = None
        invoice.extraction_confidence = 0.95
        logger.info("Validation OK: %s", source_file)

    return invoice
