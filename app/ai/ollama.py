"""Small client for the local Ollama server. The only place that does network calls."""

from __future__ import annotations

import json
import os
from typing import Any, Protocol

import requests

TIMEOUT_SECONDS = 60
TEMPERATURE = 0.3
# The analysis prompt with its examples is about 2800 tokens, so the default 2048
# would cut it off. 8192 makes Ollama crash on load when free RAM is low.
CONTEXT_TOKENS = 4096
# The longest normal answer (an analysis) is about 400 tokens. When the model
# starts rambling it runs on for 30+ seconds and the JSON breaks anyway.
MAX_ANSWER_TOKENS = 900

DEFAULT_URL = "http://localhost:11434"
DEFAULT_MODEL = "gemma3:4b"

Message = dict[str, str]  # {"role": "system" | "user" | "assistant", "content": "..."}


class AIError(Exception):
    """Base class for everything this package raises."""


class ModelUnavailable(AIError):
    """Ollama cannot be reached, timed out or answered with an error status."""


class ModelBadOutput(AIError):
    """The model answered, but not with something usable."""


class ChatClient(Protocol):
    def chat_json(self, messages: list[Message], schema: dict[str, Any]) -> Any: ...

    def chat_text(self, messages: list[Message]) -> str: ...


class OllamaClient:
    def __init__(
        self,
        url: str | None = None,
        model: str | None = None,
        timeout: float = TIMEOUT_SECONDS,
    ) -> None:
        self.url = (url or os.environ.get("OLLAMA_URL") or DEFAULT_URL).rstrip("/")
        self.model = model or os.environ.get("OLLAMA_MODEL") or DEFAULT_MODEL
        self.timeout = timeout

    def _chat(self, messages: list[Message], schema: dict[str, Any] | None) -> str:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": TEMPERATURE,
                "num_ctx": CONTEXT_TOKENS,
                "num_predict": MAX_ANSWER_TOKENS,
            },
        }
        if schema is not None:
            body["format"] = schema

        # error messages never include the request, so entry text cannot leak into logs
        try:
            response = requests.post(f"{self.url}/api/chat", json=body, timeout=self.timeout)
        except requests.Timeout as exc:
            raise ModelUnavailable("the model did not answer in time") from exc
        except requests.RequestException as exc:
            raise ModelUnavailable("the model server is not reachable") from exc

        if response.status_code != 200:
            raise ModelUnavailable(f"the model server answered with status {response.status_code}")

        try:
            content = response.json()["message"]["content"]
        except (ValueError, KeyError, TypeError) as exc:
            raise ModelBadOutput("unexpected response from the model server") from exc
        if not isinstance(content, str) or not content.strip():
            raise ModelBadOutput("the model returned an empty message")
        return content

    def chat_json(self, messages: list[Message], schema: dict[str, Any]) -> Any:
        """Ask for an answer that follows the given JSON schema and return it parsed."""
        content = self._chat(messages, schema)
        try:
            return json.loads(content)
        except ValueError as exc:
            raise ModelBadOutput("the model returned invalid JSON") from exc

    def chat_text(self, messages: list[Message]) -> str:
        return self._chat(messages, None).strip()


def get_client(client: ChatClient | None = None) -> ChatClient:
    """The given client, or a fresh one built from OLLAMA_URL and OLLAMA_MODEL."""
    return client if client is not None else OllamaClient()


def chat_json(messages: list[Message], schema: dict[str, Any]) -> Any:
    return OllamaClient().chat_json(messages, schema)


def chat_text(messages: list[Message]) -> str:
    return OllamaClient().chat_text(messages)
