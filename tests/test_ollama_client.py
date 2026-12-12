"""Local Ollama client tests using mocked HTTP. No cloud APIs."""

from __future__ import annotations

from unittest.mock import Mock

import httpx
import pytest

from invoice_ai.ai.ollama_client import OllamaClient, OllamaError


def test_generate_returns_message_content(monkeypatch: pytest.MonkeyPatch) -> None:
    response = Mock()
    response.raise_for_status = Mock()
    response.json.return_value = {"message": {"content": '{"vendor_name":"Acme"}'}}
    monkeypatch.setattr("invoice_ai.ai.ollama_client.httpx.post", lambda *args, **kwargs: response)

    client = OllamaClient()
    text = client.generate("extract this", system="sys", json_mode=True)
    assert "Acme" in text


def test_generate_raises_on_http_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*args: object, **kwargs: object) -> None:
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr("invoice_ai.ai.ollama_client.httpx.post", boom)
    client = OllamaClient()
    with pytest.raises(OllamaError):
        client.generate("hello")
