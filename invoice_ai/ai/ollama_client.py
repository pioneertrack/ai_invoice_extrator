"""HTTP client for a local Ollama server. Invoice text is sent only to localhost."""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class OllamaError(RuntimeError):
    """Raised when the local Ollama server cannot complete a request."""


class OllamaClient:
    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "qwen3:8b",
        timeout_seconds: float = 180.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = httpx.Timeout(timeout_seconds, connect=10.0)

    def is_available(self) -> bool:
        try:
            response = httpx.get(f"{self.base_url}/api/tags", timeout=httpx.Timeout(5.0, connect=3.0))
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("Ollama is not reachable at %s: %s", self.base_url, exc)
            return False
        return True

    def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        json_mode: bool = True,
    ) -> str:
        """Send a local inference request and return the model text."""
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "think": False,
            "options": {"temperature": 0.0},
        }
        if json_mode:
            payload["format"] = "json"

        logger.info("LLM request: model=%s json_mode=%s prompt_chars=%s", self.model, json_mode, len(prompt))
        try:
            response = self._post_chat(payload)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in {400, 422} and "think" in payload:
                logger.info("Retrying LLM request without think=false (server rejected the field)")
                payload.pop("think", None)
                try:
                    response = self._post_chat(payload)
                except httpx.HTTPStatusError as retry_exc:
                    raise OllamaError(f"Ollama request failed: {retry_exc}") from retry_exc
            else:
                raise OllamaError(f"Ollama request failed: {exc}") from exc

        content = _message_content(response)
        logger.info("LLM response received: chars=%s", len(content))
        return content

    def _post_chat(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/api/chat"
        try:
            response = httpx.post(url, json=payload, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPStatusError:
            raise
        except httpx.HTTPError as exc:
            raise OllamaError(f"Ollama request failed: {exc}") from exc
        except ValueError as exc:
            raise OllamaError("Ollama returned a non-JSON response") from exc
        if not isinstance(data, dict):
            raise OllamaError("Ollama returned an unexpected payload")
        if data.get("error"):
            raise OllamaError(str(data["error"]))
        return data


def _message_content(payload: dict[str, Any]) -> str:
    message = payload.get("message")
    if isinstance(message, dict) and isinstance(message.get("content"), str):
        return message["content"]
    if isinstance(payload.get("response"), str):
        return payload["response"]
    raise OllamaError("Ollama response did not include message content")
