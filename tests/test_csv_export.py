"""CSV generation tests."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from invoice_ai.export.csv_exporter import LINE_ITEM_COLUMNS, INVOICES_COLUMNS, export_invoices
from invoice_ai.models.invoice import Invoice, LineItem, ValidationStatus


def test_csv_generation(tmp_path: Path) -> None:
    invoices = [
        Invoice(
            source_file="a.pdf",
            vendor_name="ABC Supply",
            invoice_number="INV-1023",
            invoice_date="2026-09-28",
            currency="USD",
            line_items=[LineItem(description="Product A", quantity=10, unit_price=15, line_total=150)],
            subtotal=150,
            tax=12,
            shipping=0,
            invoice_total=162,
            calculated_total=162,
            difference=0,
            validation_status=ValidationStatus.OK,
            extraction_confidence=0.95,
        ),
        Invoice(
            source_file="b.pdf",
            vendor_name="Review Vendor",
            invoice_number="INV-9",
            invoice_date="2026-01-01",
            line_items=[LineItem(description="Item", quantity=1, unit_price=10, line_total=9)],
            invoice_total=9,
            calculated_total=9,
            difference=0,
            validation_status=ValidationStatus.REVIEW,
            error_message="Line 1 arithmetic mismatch",
        ),
    ]

    paths = export_invoices(invoices, tmp_path)
    invoices_df = pd.read_csv(paths["invoices"])
    lines_df = pd.read_csv(paths["line_items"])
    review_df = pd.read_csv(paths["review"])

    assert list(invoices_df.columns) == INVOICES_COLUMNS
    assert list(lines_df.columns) == LINE_ITEM_COLUMNS
    assert len(invoices_df) == 2
    assert len(lines_df) == 2
    assert len(review_df) == 1
    assert review_df.iloc[0]["source_file"] == "b.pdf"
    assert invoices_df.iloc[0]["vendor_name"] == "ABC Supply"
    assert lines_df.iloc[0]["description"] == "Product A"
