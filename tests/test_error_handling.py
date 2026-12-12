"""Error-handling tests: one failure must not stop the rest of a batch."""

from __future__ import annotations

from pathlib import Path

from invoice_ai.config.settings import Settings
from invoice_ai.models.invoice import ValidationStatus
from invoice_ai.pdf.extractor import PdfType, extract_pdf
from invoice_ai.processing.invoice_processor import InvoiceProcessor
from tests.pdf_helpers import write_text_pdf
from tests.test_processor import FakeOllamaClient


def test_llm_failure_marks_error_and_continues(
    tmp_path: Path, sample_invoice_text: str, sample_llm_json: str
) -> None:
    write_text_pdf(tmp_path / "a-good.pdf", [sample_invoice_text])
    write_text_pdf(tmp_path / "b-fail.pdf", [sample_invoice_text])

    class SequenceClient(FakeOllamaClient):
        def generate(self, prompt: str, *, system: str | None = None, json_mode: bool = True) -> str:
            self.calls += 1
            # a-good.pdf is processed first (sorted by name) and succeeds in one call.
            if self.calls == 1:
                return sample_llm_json
            return "not json"

    settings = Settings(ocr_enabled=False, output_directory=tmp_path / "out")
    processor = InvoiceProcessor(settings, client=SequenceClient("unused"))
    result = processor.process_folder(tmp_path, tmp_path / "out", check_ollama=False)

    statuses = {invoice.source_file: invoice.validation_status for invoice in result.invoices}
    assert statuses["a-good.pdf"] == ValidationStatus.OK
    assert statuses["b-fail.pdf"] == ValidationStatus.ERROR
    assert "parse" in (result.invoices[1].error_message or "").lower() or "JSON" in (
        result.invoices[1].error_message or ""
    )


def test_extract_pdf_does_not_raise_on_corrupt_file(tmp_path: Path) -> None:
    bad = tmp_path / "corrupt.pdf"
    bad.write_bytes(b"nope")
    result = extract_pdf(bad, settings=Settings())
    assert result.pdf_type == PdfType.ERROR
    assert result.error_message
