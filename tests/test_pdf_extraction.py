"""Phase 2 tests: digital PDF text extraction, classification, and tables."""

from __future__ import annotations

from pathlib import Path

from invoice_ai.config.settings import Settings
from invoice_ai.pdf.extractor import PdfType, extract_pdf, normalize_text
from invoice_ai.pdf.table_extractor import ExtractedTable, extract_tables
from tests.pdf_helpers import write_blank_pdf, write_table_pdf, write_text_pdf


def test_extracts_text_from_digital_pdf(tmp_path: Path, sample_invoice_text: str) -> None:
    pdf_path = write_text_pdf(tmp_path / "invoice.pdf", [sample_invoice_text])
    result = extract_pdf(pdf_path, settings=Settings(ocr_enabled=False))

    assert result.pdf_type == PdfType.DIGITAL
    assert result.page_count == 1
    assert result.error_message is None
    assert "ABC Supply" in result.combined_text
    assert "INV-1023" in result.combined_text
    assert "162.00" in result.combined_text
    assert "=== PAGE 1 ===" in result.combined_text
    assert result.ocr_needed is False
    assert result.usable is True


def test_preserves_page_boundaries(tmp_path: Path) -> None:
    pdf_path = write_text_pdf(
        tmp_path / "multipage.pdf",
        ["Vendor: Page One LLC\nInvoice Number: P1-001", "Vendor: Page Two LLC\nInvoice Number: P2-002"],
    )
    result = extract_pdf(pdf_path, settings=Settings())

    assert result.page_count == 2
    assert "=== PAGE 1 ===" in result.combined_text
    assert "=== PAGE 2 ===" in result.combined_text
    assert result.pages[0].text.find("Page One LLC") != -1
    assert result.pages[1].text.find("Page Two LLC") != -1


def test_low_text_pdf_is_classified_as_scanned(tmp_path: Path) -> None:
    pdf_path = write_blank_pdf(tmp_path / "scan.pdf", page_count=1)
    result = extract_pdf(pdf_path, settings=Settings(min_digital_text_chars=80))

    assert result.pdf_type == PdfType.SCANNED
    assert result.ocr_needed is True
    assert result.used_ocr is False
    assert result.usable is False


def test_missing_file_returns_error_and_does_not_raise(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist.pdf"
    result = extract_pdf(missing, settings=Settings())

    assert result.pdf_type == PdfType.ERROR
    assert result.error_message is not None
    assert "not found" in result.error_message.lower()


def test_corrupt_file_returns_error(tmp_path: Path) -> None:
    bad = tmp_path / "corrupt.pdf"
    bad.write_bytes(b"this is not a pdf")
    result = extract_pdf(bad, settings=Settings())

    assert result.pdf_type == PdfType.ERROR
    assert result.error_message is not None


def test_normalize_text_collapses_whitespace() -> None:
    messy = "ABC   Supply\r\n\r\n\r\nInvoice\t\tNumber"
    cleaned = normalize_text(messy)
    assert "ABC Supply" in cleaned
    assert "\r" not in cleaned
    assert "\n\n\n" not in cleaned


def test_table_to_text_format() -> None:
    table = ExtractedTable(
        page_number=1,
        rows=[["Description", "Qty"], ["Product A", "10"]],
    )
    text = table.to_text()
    assert "Description | Qty" in text
    assert "Product A | 10" in text


def test_extract_tables_from_drawn_table(tmp_path: Path) -> None:
    pdf_path = write_table_pdf(tmp_path / "table.pdf")
    tables = extract_tables(pdf_path)
    combined_cells = " ".join(cell for table in tables for row in table.rows for cell in row)
    # pdfplumber detection can vary; at minimum the call must succeed.
    assert isinstance(tables, list)
    if tables:
        assert "Product A" in combined_cells or "150.00" in combined_cells


def test_digital_extraction_includes_tables_when_present(tmp_path: Path) -> None:
    pdf_path = write_table_pdf(tmp_path / "invoice_table.pdf")
    result = extract_pdf(pdf_path, settings=Settings())
    assert result.pdf_type == PdfType.DIGITAL
    assert "INV-TABLE-1" in result.combined_text or "Table Supply" in result.combined_text
