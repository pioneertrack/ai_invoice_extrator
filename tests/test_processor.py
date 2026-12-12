"""End-to-end processing tests using a fake local LLM. Ollama is not required."""

from __future__ import annotations

from pathlib import Path

from invoice_ai.ai.ollama_client import OllamaError
from invoice_ai.config.settings import Settings
from invoice_ai.models.invoice import ValidationStatus
from invoice_ai.processing.invoice_processor import InvoiceProcessor
from tests.pdf_helpers import write_text_pdf


class FakeOllamaClient:
    def __init__(self, responses: list[str] | str, available: bool = True) -> None:
        self.responses = [responses] if isinstance(responses, str) else list(responses)
        self.available = available
        self.calls = 0

    def is_available(self) -> bool:
        return self.available

    def generate(self, prompt: str, *, system: str | None = None, json_mode: bool = True) -> str:
        self.calls += 1
        if not self.responses:
            raise OllamaError("No fake response configured")
        if len(self.responses) == 1:
            return self.responses[0]
        return self.responses.pop(0)


def test_process_invoice_with_mock_llm(
    tmp_path: Path, sample_invoice_text: str, sample_llm_json: str
) -> None:
    pdf_path = write_text_pdf(tmp_path / "invoice.pdf", [sample_invoice_text])
    settings = Settings(ocr_enabled=False, output_directory=tmp_path / "out")
    settings.ensure_directories()
    processor = InvoiceProcessor(settings, client=FakeOllamaClient(sample_llm_json))
    invoice = processor.process_file(pdf_path)

    assert invoice.validation_status == ValidationStatus.OK
    assert invoice.vendor_name == "ABC Supply"
    assert invoice.invoice_number == "INV-1023"
    assert invoice.calculated_total == 162.0


def test_json_retry_then_success(tmp_path: Path, sample_invoice_text: str, sample_llm_json: str) -> None:
    pdf_path = write_text_pdf(tmp_path / "invoice.pdf", [sample_invoice_text])
    settings = Settings(ocr_enabled=False)
    client = FakeOllamaClient(["not json", sample_llm_json])
    processor = InvoiceProcessor(settings, client=client)
    invoice = processor.process_file(pdf_path)
    assert client.calls == 2
    assert invoice.validation_status == ValidationStatus.OK


def test_batch_continues_after_one_failure(
    tmp_path: Path, sample_invoice_text: str, sample_llm_json: str
) -> None:
    good = write_text_pdf(tmp_path / "good.pdf", [sample_invoice_text])
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"this is not a pdf")
    settings = Settings(ocr_enabled=False, output_directory=tmp_path / "out")
    processor = InvoiceProcessor(settings, client=FakeOllamaClient(sample_llm_json))
    result = processor.process_folder(tmp_path, tmp_path / "out", check_ollama=False)

    assert result.total == 2
    statuses = {invoice.source_file: invoice.validation_status for invoice in result.invoices}
    assert statuses[good.name] == ValidationStatus.OK
    assert statuses[bad.name] == ValidationStatus.ERROR
    assert (tmp_path / "out" / "invoices.csv").is_file()


def test_stops_when_ollama_unavailable(tmp_path: Path) -> None:
    settings = Settings(ocr_enabled=False)
    processor = InvoiceProcessor(settings, client=FakeOllamaClient("{}", available=False))
    result = processor.process_folder(tmp_path, tmp_path, check_ollama=True)
    assert result.invoices == []
    assert result.stopped_reason is not None
    assert "Ollama" in result.stopped_reason
