"""Extract tabular data from digital PDFs using pdfplumber."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ExtractedTable:
    page_number: int
    rows: list[list[str]]

    def to_text(self) -> str:
        if not self.rows:
            return ""
        rendered: list[str] = []
        for row in self.rows:
            cells = [(cell or "").replace("\n", " ").strip() for cell in row]
            rendered.append(" | ".join(cells))
        return "\n".join(rendered)


def _clean_rows(raw_table: list[list[str | None]]) -> list[list[str]]:
    cleaned: list[list[str]] = []
    for row in raw_table:
        if row is None:
            continue
        cells = [(cell or "").replace("\n", " ").strip() for cell in row]
        if any(cells):
            cleaned.append(cells)
    return cleaned


def _is_meaningful_table(rows: list[list[str]]) -> bool:
    if len(rows) < 2:
        return False
    non_empty_cells = sum(1 for row in rows for cell in row if cell)
    return non_empty_cells >= 4


def extract_tables(pdf_path: Path) -> list[ExtractedTable]:
    """Return tables found in a digital PDF. Failures are logged and skipped."""
    try:
        import pdfplumber
    except ImportError:
        logger.error("pdfplumber is not installed; table extraction skipped")
        return []

    tables: list[ExtractedTable] = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for index, page in enumerate(pdf.pages, start=1):
                try:
                    raw_tables = page.extract_tables() or []
                except Exception:
                    logger.exception(
                        "Table extraction failed for %s page %s", pdf_path.name, index
                    )
                    continue
                for raw in raw_tables:
                    rows = _clean_rows(raw)
                    if _is_meaningful_table(rows):
                        tables.append(ExtractedTable(page_number=index, rows=rows))
    except Exception:
        logger.exception("Could not open PDF for table extraction: %s", pdf_path)
        return []

    logger.info("Extracted %s table(s) from %s", len(tables), pdf_path.name)
    return tables
