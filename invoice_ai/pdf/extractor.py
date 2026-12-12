"""Hybrid PDF extraction: digital text first, scanned PDFs flagged for OCR later."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from invoice_ai.config.settings import Settings, get_settings
from invoice_ai.pdf.table_extractor import ExtractedTable, extract_tables
from invoice_ai.utils.logging_config import log_stage_error

logger = logging.getLogger(__name__)

_CID_RE = re.compile(r"\(cid:\d+\)", re.IGNORECASE)
_WHITESPACE_RE = re.compile(r"[ \t]+")
_BLANK_LINES_RE = re.compile(r"\n{3,}")


class PdfType(str, Enum):
    DIGITAL = "digital"
    SCANNED = "scanned"
    EMPTY = "empty"
    ERROR = "error"


@dataclass
class PageContent:
    page_number: int
    text: str
    char_count: int


@dataclass
class ExtractionResult:
    source_file: Path
    pdf_type: PdfType
    page_count: int
    pages: list[PageContent] = field(default_factory=list)
    tables: list[ExtractedTable] = field(default_factory=list)
    combined_text: str = ""
    used_ocr: bool = False
    ocr_needed: bool = False
    error_message: str | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def usable(self) -> bool:
        return self.pdf_type == PdfType.DIGITAL and bool(self.combined_text.strip())


def normalize_text(text: str) -> str:
    """Collapse noisy whitespace while keeping page/line structure."""
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _CID_RE.sub(" ", cleaned)
    cleaned = "\n".join(_WHITESPACE_RE.sub(" ", line).strip() for line in cleaned.split("\n"))
    cleaned = _BLANK_LINES_RE.sub("\n\n", cleaned)
    return cleaned.strip()


def _usable_char_count(text: str) -> int:
    without_cid = _CID_RE.sub("", text)
    alnum = re.sub(r"[^0-9A-Za-z]", "", without_cid)
    return len(alnum)


def _extract_page_text(page: object) -> str:
    """Prefer layout-aware blocks; fall back to plain text."""
    try:
        blocks = page.get_text("blocks")  # type: ignore[attr-defined]
    except Exception:
        blocks = []

    if blocks:
        text_blocks = [block for block in blocks if len(block) >= 7 and block[6] == 0]
        text_blocks.sort(key=lambda block: (round(float(block[1]), 1), round(float(block[0]), 1)))
        pieces = [str(block[4]).strip() for block in text_blocks if str(block[4]).strip()]
        if pieces:
            return "\n".join(pieces)

    try:
        return str(page.get_text("text") or "")  # type: ignore[attr-defined]
    except Exception:
        return ""


def _classify(total_usable_chars: int, page_count: int, threshold: int) -> PdfType:
    if page_count == 0:
        return PdfType.EMPTY
    if total_usable_chars >= threshold:
        return PdfType.DIGITAL
    if total_usable_chars == 0:
        return PdfType.EMPTY if page_count == 0 else PdfType.SCANNED
    return PdfType.SCANNED


def format_document_text(
    pages: list[PageContent],
    tables: list[ExtractedTable],
    max_chars: int,
) -> str:
    sections: list[str] = []
    for page in pages:
        if not page.text.strip():
            continue
        sections.append(f"=== PAGE {page.page_number} ===\n{page.text}")

    if tables:
        table_parts = ["=== TABLES ==="]
        for table in tables:
            table_parts.append(f"-- Table (page {table.page_number}) --")
            table_parts.append(table.to_text())
        sections.append("\n".join(table_parts))

    combined = normalize_text("\n\n".join(sections))
    if len(combined) > max_chars:
        combined = combined[:max_chars].rstrip() + "\n[TRUNCATED]"
    return combined


def extract_pdf(pdf_path: Path, settings: Settings | None = None) -> ExtractionResult:
    """Extract text (and tables when digital) from a single PDF. Never raises."""
    settings = settings or get_settings()
    path = Path(pdf_path)

    logger.info("PDF loading: %s", path.name)

    if not path.is_file():
        message = f"File not found: {path}"
        log_stage_error(logger, path.name, "PDF loading", message)
        return ExtractionResult(
            source_file=path,
            pdf_type=PdfType.ERROR,
            page_count=0,
            error_message=message,
        )

    try:
        import pymupdf
    except ImportError:
        message = "PyMuPDF is not installed"
        log_stage_error(logger, path.name, "PDF loading", message)
        return ExtractionResult(
            source_file=path,
            pdf_type=PdfType.ERROR,
            page_count=0,
            error_message=message,
        )

    try:
        document = pymupdf.open(path)
    except Exception as exc:
        message = f"Could not open PDF: {exc}"
        log_stage_error(logger, path.name, "PDF loading", message)
        return ExtractionResult(
            source_file=path,
            pdf_type=PdfType.ERROR,
            page_count=0,
            error_message=message,
        )

    pages: list[PageContent] = []
    try:
        if document.is_encrypted and not document.authenticate(""):
            message = "PDF is encrypted and cannot be opened without a password"
            log_stage_error(logger, path.name, "PDF loading", message)
            return ExtractionResult(
                source_file=path,
                pdf_type=PdfType.ERROR,
                page_count=document.page_count,
                error_message=message,
            )

        logger.info("Text extraction: %s (%s page(s))", path.name, document.page_count)
        for index, page in enumerate(document, start=1):
            raw = _extract_page_text(page)
            normalized = normalize_text(raw)
            pages.append(
                PageContent(
                    page_number=index,
                    text=normalized,
                    char_count=_usable_char_count(normalized),
                )
            )
    except Exception as exc:
        message = f"Text extraction failed: {exc}"
        log_stage_error(logger, path.name, "text extraction", message)
        return ExtractionResult(
            source_file=path,
            pdf_type=PdfType.ERROR,
            page_count=len(pages),
            pages=pages,
            error_message=message,
        )
    finally:
        document.close()

    total_usable = sum(page.char_count for page in pages)
    pdf_type = _classify(total_usable, len(pages), settings.min_digital_text_chars)
    warnings: list[str] = []
    tables: list[ExtractedTable] = []
    used_ocr = False
    ocr_needed = False
    error_message: str | None = None

    if pdf_type == PdfType.DIGITAL:
        tables = extract_tables(path)
        combined = format_document_text(pages, tables, settings.max_llm_text_chars)
        logger.info(
            "Digital PDF extracted: %s (usable_chars=%s, tables=%s)",
            path.name,
            total_usable,
            len(tables),
        )
    elif pdf_type == PdfType.SCANNED:
        ocr_needed = True
        combined = format_document_text(pages, [], settings.max_llm_text_chars)
        warnings.append("Little or no selectable text; OCR fallback will be used if enabled.")
        logger.info("Scanned/low-text PDF flagged: %s (usable_chars=%s)", path.name, total_usable)
    else:
        combined = ""
        error_message = "PDF contains no extractable text"
        logger.info("Empty PDF: %s", path.name)

    return ExtractionResult(
        source_file=path,
        pdf_type=pdf_type,
        page_count=len(pages),
        pages=pages,
        tables=tables,
        combined_text=combined,
        used_ocr=used_ocr,
        ocr_needed=ocr_needed,
        error_message=error_message,
        warnings=warnings,
    )
