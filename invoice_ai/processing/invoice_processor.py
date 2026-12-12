"""Orchestrate sequential local invoice processing. One PDF failure does not stop the batch."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from invoice_ai.ai.ollama_client import OllamaClient, OllamaError
from invoice_ai.ai.parser import JsonParseError, parse_extracted_invoice
from invoice_ai.ai.prompts import STRICT_RETRY_PROMPT, SYSTEM_PROMPT, build_user_prompt
from invoice_ai.config.settings import Settings
from invoice_ai.export.csv_exporter import export_invoices
from invoice_ai.models.invoice import Invoice, ValidationStatus
from invoice_ai.pdf.extractor import PdfType, extract_pdf, normalize_text
from invoice_ai.pdf.ocr import ocr_pdf
from invoice_ai.utils.file_utils import list_pdf_files
from invoice_ai.utils.logging_config import log_stage_error
from invoice_ai.validation.invoice_validator import error_invoice, validate_invoice

logger = logging.getLogger(__name__)

ProgressCallback = Callable[["ProgressUpdate"], None]


@dataclass
class ProgressUpdate:
    current: int
    total: int
    filename: str
    message: str
    status: str | None = None


@dataclass
class BatchResult:
    invoices: list[Invoice] = field(default_factory=list)
    output_files: dict[str, Path] = field(default_factory=dict)
    stopped_reason: str | None = None

    @property
    def total(self) -> int:
        return len(self.invoices)

    @property
    def successful(self) -> int:
        return sum(1 for invoice in self.invoices if invoice.validation_status == ValidationStatus.OK)

    @property
    def review_required(self) -> int:
        return sum(1 for invoice in self.invoices if invoice.validation_status == ValidationStatus.REVIEW)

    @property
    def errors(self) -> int:
        return sum(1 for invoice in self.invoices if invoice.validation_status == ValidationStatus.ERROR)


class InvoiceProcessor:
    def __init__(self, settings: Settings, client: OllamaClient | None = None) -> None:
        self.settings = settings
        self.client = client or OllamaClient(
            base_url=settings.ollama_url,
            model=settings.ollama_model,
        )

    def process_folder(
        self,
        input_folder: Path,
        output_folder: Path | None = None,
        progress: ProgressCallback | None = None,
        check_ollama: bool = True,
    ) -> BatchResult:
        pdfs = list_pdf_files(input_folder)
        output = output_folder or self.settings.resolved_output_directory
        result = BatchResult()

        if check_ollama and not self.client.is_available():
            message = (
                f"Cannot reach Ollama at {self.settings.ollama_url}. "
                "Start Ollama locally and try again. No invoice data was sent anywhere else."
            )
            logger.error(message)
            result.stopped_reason = message
            return result

        if not pdfs:
            result.stopped_reason = f"No PDF files found in {input_folder}"
            return result

        for index, pdf_path in enumerate(pdfs, start=1):
            _emit(
                progress,
                ProgressUpdate(
                    current=index - 1,
                    total=len(pdfs),
                    filename=pdf_path.name,
                    message=f"Processing {pdf_path.name}",
                ),
            )
            invoice = self.process_file(pdf_path)
            result.invoices.append(invoice)
            _emit(
                progress,
                ProgressUpdate(
                    current=index,
                    total=len(pdfs),
                    filename=pdf_path.name,
                    message=f"Finished {pdf_path.name}",
                    status=invoice.validation_status.value,
                ),
            )

        try:
            result.output_files = export_invoices(result.invoices, output)
        except Exception as exc:
            logger.exception("CSV export failed")
            result.stopped_reason = f"CSV export failed: {exc}"

        return result

    def process_file(self, pdf_path: Path) -> Invoice:
        """Process one PDF. Always returns an Invoice; never raises to the caller."""
        source = pdf_path.name
        try:
            return self._process_file(pdf_path)
        except Exception as exc:
            message = f"Unexpected processing error: {exc}"
            log_stage_error(logger, source, "processing", message)
            logger.exception("Invoice failed: %s", source)
            return error_invoice(source, message)

    def _process_file(self, pdf_path: Path) -> Invoice:
        source = pdf_path.name
        extraction = extract_pdf(pdf_path, self.settings)
        extra_issues: list[str] = []

        if extraction.pdf_type == PdfType.ERROR:
            return error_invoice(source, extraction.error_message or "PDF loading failed")

        text = extraction.combined_text
        if extraction.ocr_needed:
            if self.settings.ocr_enabled:
                ocr = ocr_pdf(pdf_path, self.settings.max_llm_text_chars)
                if ocr.ok:
                    text = ocr.text
                    if ocr.average_confidence is not None and ocr.average_confidence < 0.6:
                        extra_issues.append("Low OCR confidence")
                else:
                    extra_issues.append(ocr.error_message or "OCR failed")
                    if not text.strip():
                        return error_invoice(source, ocr.error_message or "OCR failed")
            elif not text.strip():
                return error_invoice(source, "Scanned PDF has no selectable text and OCR is disabled")

        text = normalize_text(text)
        if len(text) > self.settings.max_llm_text_chars:
            text = text[: self.settings.max_llm_text_chars].rstrip() + "\n[TRUNCATED]"

        if not text.strip():
            return error_invoice(source, extraction.error_message or "No extractable text")

        extracted = self._extract_with_llm(source, text)
        if extracted is None:
            return error_invoice(source, "LLM extraction failed: could not parse JSON")

        return validate_invoice(
            extracted,
            tolerance=self.settings.validation_tolerance,
            source_file=source,
            extra_issues=extra_issues,
        )

    def _extract_with_llm(self, source: str, text: str):
        prompt = build_user_prompt(text)
        try:
            raw = self.client.generate(prompt, system=SYSTEM_PROMPT, json_mode=True)
            return parse_extracted_invoice(raw)
        except (OllamaError, JsonParseError) as exc:
            log_stage_error(logger, source, "JSON parsing" if isinstance(exc, JsonParseError) else "LLM request", str(exc))
            logger.info("Retrying LLM request once with a stricter prompt: %s", source)
            try:
                raw = self.client.generate(prompt, system=STRICT_RETRY_PROMPT, json_mode=True)
                return parse_extracted_invoice(raw)
            except (OllamaError, JsonParseError) as retry_exc:
                log_stage_error(logger, source, "JSON parsing", str(retry_exc))
                return None


def _emit(callback: ProgressCallback | None, update: ProgressUpdate) -> None:
    if callback is None:
        return
    callback(update)
