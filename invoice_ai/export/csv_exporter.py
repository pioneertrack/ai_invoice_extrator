"""Write invoice CSV files locally with pandas."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from invoice_ai.models.invoice import Invoice, ValidationStatus
from invoice_ai.utils.file_utils import ensure_directory

logger = logging.getLogger(__name__)

INVOICES_COLUMNS = [
    "source_file",
    "vendor_name",
    "invoice_number",
    "invoice_date",
    "currency",
    "subtotal",
    "tax",
    "shipping",
    "invoice_total",
    "calculated_total",
    "difference",
    "validation_status",
    "extraction_confidence",
    "error_message",
]

LINE_ITEM_COLUMNS = [
    "source_file",
    "invoice_number",
    "vendor_name",
    "description",
    "quantity",
    "unit_price",
    "line_total",
]


def export_invoices(invoices: list[Invoice], output_directory: Path) -> dict[str, Path]:
    """Write invoices.csv, invoice_line_items.csv, and review_required.csv."""
    logger.info("CSV export: %s invoice(s) -> %s", len(invoices), output_directory)
    ensure_directory(output_directory)

    invoice_rows = [_invoice_row(invoice) for invoice in invoices]
    invoices_df = pd.DataFrame(invoice_rows, columns=INVOICES_COLUMNS)

    line_rows: list[dict[str, object]] = []
    for invoice in invoices:
        for item in invoice.line_items:
            line_rows.append(
                {
                    "source_file": invoice.source_file,
                    "invoice_number": invoice.invoice_number,
                    "vendor_name": invoice.vendor_name,
                    "description": item.description,
                    "quantity": item.quantity,
                    "unit_price": item.unit_price,
                    "line_total": item.line_total,
                }
            )
    lines_df = pd.DataFrame(line_rows, columns=LINE_ITEM_COLUMNS)

    review_df = invoices_df[invoices_df["validation_status"] == ValidationStatus.REVIEW.value]

    paths = {
        "invoices": output_directory / "invoices.csv",
        "line_items": output_directory / "invoice_line_items.csv",
        "review": output_directory / "review_required.csv",
    }
    _write_csv(invoices_df, paths["invoices"])
    _write_csv(lines_df, paths["line_items"])
    _write_csv(review_df, paths["review"])
    logger.info("CSV export complete")
    return paths


def _invoice_row(invoice: Invoice) -> dict[str, object]:
    return {
        "source_file": invoice.source_file,
        "vendor_name": invoice.vendor_name,
        "invoice_number": invoice.invoice_number,
        "invoice_date": invoice.invoice_date,
        "currency": invoice.currency,
        "subtotal": invoice.subtotal,
        "tax": invoice.tax,
        "shipping": invoice.shipping,
        "invoice_total": invoice.invoice_total,
        "calculated_total": invoice.calculated_total,
        "difference": invoice.difference,
        "validation_status": invoice.validation_status.value,
        "extraction_confidence": invoice.extraction_confidence,
        "error_message": invoice.error_message,
    }


def _write_csv(frame: pd.DataFrame, path: Path) -> None:
    frame.to_csv(path, index=False, encoding="utf-8-sig")
