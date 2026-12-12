"""JSON parsing tests for noisy local-LLM output."""

from __future__ import annotations

import pytest

from invoice_ai.ai.parser import JsonParseError, parse_extracted_invoice, parse_json_object


def test_parse_clean_json(sample_llm_json: str) -> None:
    invoice = parse_extracted_invoice(sample_llm_json)
    assert invoice.vendor_name == "ABC Supply"
    assert invoice.invoice_number == "INV-1023"
    assert invoice.invoice_total == 162.0
    assert len(invoice.line_items) == 1
    assert invoice.line_items[0].description == "Product A"


def test_parse_json_inside_markdown_fence(sample_llm_json: str) -> None:
    wrapped = f"Here you go:\n```json\n{sample_llm_json}\n```\n"
    data = parse_json_object(wrapped)
    assert data["vendor_name"] == "ABC Supply"


def test_parse_json_with_think_tags(sample_llm_json: str) -> None:
    wrapped = f"<think>I will extract fields</think>\n{sample_llm_json}"
    invoice = parse_extracted_invoice(wrapped)
    assert invoice.invoice_number == "INV-1023"


def test_parse_json_with_trailing_comma() -> None:
    messy = '{"vendor_name": "Acme", "invoice_number": "1", "line_items": [],}'
    data = parse_json_object(messy)
    assert data["vendor_name"] == "Acme"


def test_parse_rejects_non_object() -> None:
    with pytest.raises(JsonParseError):
        parse_json_object("[1, 2, 3]")


def test_parse_rejects_plain_text() -> None:
    with pytest.raises(JsonParseError):
        parse_json_object("sorry, I cannot help with that")
