"""Thin, transparent client for a local Ollama server.

Uses the HTTP /api/chat endpoint directly via `requests` so the whole agent
loop stays visible (no hidden framework). The model is loaded once by Ollama
and kept warm; we never reload weights per step.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import requests


class OllamaError(RuntimeError):
    """Raised for connection / model / API problems with the local server."""


@dataclass
class LLMResponse:
    content: str
    latency_s: float
    prompt_tokens: int = 0
    eval_tokens: int = 0
    raw: dict = field(default_factory=dict)


class OllamaClient:
    def __init__(
        self,
        model: str,
        host: str = "http://localhost:11434",
        temperature: float = 0.0,
        context_length: int = 4096,
        max_tokens: int = 1024,
        format_json: bool = True,
        request_timeout: int = 180,
        keep_alive: str = "10m",
    ):
        self.model = model
        self.host = host.rstrip("/")
        self.temperature = temperature
        self.context_length = context_length
        self.max_tokens = max_tokens
        self.format_json = format_json
        self.request_timeout = request_timeout
        # Keep the model resident between steps so we never pay reload cost per call.
        self.keep_alive = keep_alive
        self._session = requests.Session()

    # -- health / preflight ------------------------------------------------

    def is_server_up(self) -> bool:
        try:
            r = self._session.get(f"{self.host}/api/tags", timeout=5)
            return r.status_code == 200
        except requests.RequestException:
            return False

    def list_models(self) -> list[str]:
        try:
            r = self._session.get(f"{self.host}/api/tags", timeout=10)
            r.raise_for_status()
            data = r.json()
        except requests.RequestException as exc:
            raise OllamaError(f"Cannot reach Ollama at {self.host}: {exc}") from exc
        return [m.get("name", "") for m in data.get("models", [])]

    def ensure_ready(self) -> None:
        """Verify the server is up and the configured model is available."""
        if not self.is_server_up():
            raise OllamaError(
                f"Ollama server not reachable at {self.host}. "
                "Start it with `ollama serve` (or open the Ollama app)."
            )
        available = self.list_models()
        # Ollama may report the model as 'name' or 'name:latest'.
        base = self.model.split(":")[0]
        if self.model not in available and not any(
            m == self.model or m.split(":")[0] == base and m.startswith(base) for m in available
        ):
            hint = f"`ollama pull {self.model}`"
            raise OllamaError(
                f"Model '{self.model}' not found in Ollama. Pull it first: {hint}. "
                f"Available: {', '.join(available) or '(none)'}"
            )

    # -- generation --------------------------------------------------------

    def chat(
        self,
        messages: list[dict[str, str]],
        force_json: bool | None = None,
        max_tokens: int | None = None,
    ) -> LLMResponse:
        """Single non-streaming chat completion.

        `max_tokens` overrides num_predict for this call (small for decision
        steps, larger for the final answer) to avoid wasting tokens/time.
        """
        use_json = self.format_json if force_json is None else force_json
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": self.temperature,
                "num_ctx": self.context_length,
                "num_predict": int(max_tokens) if max_tokens else self.max_tokens,
            },
        }
        if use_json:
            payload["format"] = "json"

        start = time.perf_counter()
        try:
            r = self._session.post(
                f"{self.host}/api/chat",
                json=payload,
                timeout=self.request_timeout,
            )
            r.raise_for_status()
            data = r.json()
        except requests.Timeout as exc:
            raise OllamaError(f"Ollama request timed out after {self.request_timeout}s") from exc
        except requests.RequestException as exc:
            raise OllamaError(f"Ollama chat request failed: {exc}") from exc

        latency = time.perf_counter() - start
        content = (data.get("message") or {}).get("content", "") or ""
        return LLMResponse(
            content=content,
            latency_s=latency,
            prompt_tokens=int(data.get("prompt_eval_count", 0) or 0),
            eval_tokens=int(data.get("eval_count", 0) or 0),
            raw=data,
        )
