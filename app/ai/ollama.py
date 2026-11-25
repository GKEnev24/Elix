"""Small client for the local Ollama server. The only place that does network calls."""

from __future__ import annotations

import json
import logging
import os
import threading
from typing import Any, Protocol

import requests

# On a CPU-only server one answer can take minutes; ELIX_AI_TIMEOUT raises the limit.
TIMEOUT_SECONDS = float(os.environ.get("ELIX_AI_TIMEOUT", "60"))
TEMPERATURE = 0.3
# The analysis prompt with its examples is about 2800 tokens, so the default 2048
# would cut it off. 8192 makes Ollama crash on load when free RAM is low.
CONTEXT_TOKENS = 4096
# The longest normal answer (an analysis) is about 400 tokens. When the model
# starts rambling it runs on for 30+ seconds and the JSON breaks anyway.
MAX_ANSWER_TOKENS = 750  # the longest real answers (6 recommendations in Bulgarian) were about 550

DEFAULT_URL = "http://localhost:11434"
DEFAULT_MODEL = "gemma3:4b"

# One GPU serves everybody. Calls beyond this many at once wait in line for
# QUEUE_WAIT_SECONDS and then fail fast with ModelBusy instead of piling up.
MAX_CONCURRENT_CALLS = max(1, int(os.environ.get("ELIX_AI_MAX_CONCURRENT", "1")))
QUEUE_WAIT_SECONDS = float(os.environ.get("ELIX_AI_QUEUE_WAIT", "20"))

# How long Ollama keeps the model in memory after the last call. The default 0
# unloads it right away so the GPU memory is free for other programs; set
# ELIX_AI_KEEP_ALIVE=30m to keep it loaded and avoid the ~20 s load on each call.
KEEP_ALIVE = os.environ.get("ELIX_AI_KEEP_ALIVE", "0")

Message = dict[str, str]  # {"role": "system" | "user" | "assistant", "content": "..."}


log = logging.getLogger(__name__)


class AIError(Exception):
    """Base class for everything this package raises."""


class ModelUnavailable(AIError):
    """Ollama cannot be reached, timed out or answered with an error status."""


class ModelBusy(ModelUnavailable):
    """Too many model calls are running; the caller should try again shortly."""


class ModelBadOutput(AIError):
    """The model answered, but not with something usable."""


class ChatClient(Protocol):
    def chat_json(self, messages: list[Message], schema: dict[str, Any]) -> Any: ...

    def chat_text(self, messages: list[Message]) -> str: ...


class _Gate:
    """Process-wide limit on how many model calls run at the same time."""

    def __init__(self, size: int, wait: float) -> None:
        self.size = size
        self.wait = wait
        self._slots = threading.BoundedSemaphore(size)

    def __enter__(self) -> None:
        if not self._slots.acquire(timeout=self.wait):
            raise ModelBusy("the model is busy with other requests")

    def __exit__(self, *exc: object) -> None:
        self._slots.release()


_gate = _Gate(MAX_CONCURRENT_CALLS, QUEUE_WAIT_SECONDS)


def configure_limits(max_concurrent: int | None = None, queue_wait: float | None = None) -> None:
    """Change the call limit (used by tests and app start-up). Do not call while requests run."""
    global _gate
    _gate = _Gate(
        max(1, max_concurrent if max_concurrent is not None else _gate.size),
        queue_wait if queue_wait is not None else _gate.wait,
    )


def model_gate() -> _Gate:
    return _gate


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

    def _post(self, body: dict[str, Any]) -> requests.Response:
        with model_gate():
            return requests.post(f"{self.url}/api/chat", json=body, timeout=self.timeout)

    def _chat(self, messages: list[Message], schema: dict[str, Any] | None) -> str:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "keep_alive": KEEP_ALIVE,
            "options": {
                "temperature": TEMPERATURE,
                "num_ctx": CONTEXT_TOKENS,
                "num_predict": MAX_ANSWER_TOKENS,
            },
        }
        if schema is not None:
            body["format"] = schema

        # Every error below is raised `from None` with a fixed message: no request,
        # response body or chained exception ever carries entry text into a log.
        try:
            response = self._post(body)
        except ModelBusy:
            raise
        except requests.Timeout:
            log.warning("model call timed out after %s s", self.timeout)
            raise ModelUnavailable("the model did not answer in time") from None
        except requests.RequestException as err:
            log.warning("model server not reachable (%s)", type(err).__name__)
            raise ModelUnavailable("the model server is not reachable") from None

        if response.status_code != 200:
            log.warning("model server answered with status %s", response.status_code)
            raise ModelUnavailable(f"the model server answered with status {response.status_code}")

        try:
            content = response.json()["message"]["content"]
        except (ValueError, KeyError, TypeError):
            raise ModelBadOutput("unexpected response from the model server") from None
        if not isinstance(content, str) or not content.strip():
            raise ModelBadOutput("the model returned an empty message")
        return content

    def chat_json(self, messages: list[Message], schema: dict[str, Any]) -> Any:
        """Ask for an answer that follows the given JSON schema and return it parsed."""
        content = self._chat(messages, schema)
        try:
            return json.loads(content)
        except ValueError:
            raise ModelBadOutput("the model returned invalid JSON") from None

    def chat_text(self, messages: list[Message]) -> str:
        return self._chat(messages, None).strip()


def warm_up(url: str | None = None, model: str | None = None) -> bool:
    """Load the model into memory without generating anything.

    Loads it with the same context size as real calls, otherwise the next real
    call would reload it. Skipped (returns False) when a call is already running,
    because then the model is loaded anyway, or when Ollama is not reachable.
    """
    client = OllamaClient(url, model)
    gate = model_gate()
    if not gate._slots.acquire(timeout=0):
        return False
    try:
        response = requests.post(
            f"{client.url}/api/generate",
            json={
                "model": client.model,
                "prompt": "",
                "keep_alive": KEEP_ALIVE,
                "options": {"num_ctx": CONTEXT_TOKENS},
            },
            timeout=client.timeout,
        )
        return response.status_code == 200
    except requests.RequestException:
        return False
    finally:
        gate._slots.release()


def start_warm_up() -> threading.Thread:
    """Run `warm_up` in a background thread, so server start never waits for it."""
    thread = threading.Thread(target=warm_up, name="elix-ai-warm-up", daemon=True)
    thread.start()
    return thread


def get_client(client: ChatClient | None = None) -> ChatClient:
    """The given client, or a fresh one built from OLLAMA_URL and OLLAMA_MODEL."""
    return client if client is not None else OllamaClient()


def chat_json(messages: list[Message], schema: dict[str, Any]) -> Any:
    return OllamaClient().chat_json(messages, schema)


def chat_text(messages: list[Message]) -> str:
    return OllamaClient().chat_text(messages)
