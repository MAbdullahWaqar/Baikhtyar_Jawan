"""Shared synchronous llama.cpp client; no cloud or alternative-engine fallback."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import requests


class LlamaCppError(RuntimeError):
    """Raised for connection / model / API problems with the local server."""


@dataclass
class LLMResponse:
    content: str
    latency_s: float
    prompt_tokens: int = 0
    eval_tokens: int = 0
    raw: dict = field(default_factory=dict)


class LlamaCppClient:
    def __init__(
        self,
        model: str,
        host: str = "http://127.0.0.1:8080/v1",
        temperature: float = 0.0,
        context_length: int = 8192,
        max_tokens: int = 1024,
        format_json: bool = True,
        request_timeout: int = 180,
        api_key: str | None = None,
    ):
        self.model = model
        self.host = host.rstrip("/")
        if not self.host.endswith("/v1"):
            self.host += "/v1"
        self.server_url = self.host.removesuffix("/v1")
        self.temperature = temperature
        self.context_length = context_length
        self.max_tokens = max_tokens
        self.format_json = format_json
        self.request_timeout = request_timeout
        self._session = requests.Session()
        self._session.trust_env = False
        if api_key:
            self._session.headers["Authorization"] = f"Bearer {api_key}"

    def _request(self, method: str, url: str, **kwargs) -> dict:
        try:
            response = self._session.request(method, url, **kwargs)
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            # URLs, response bodies and prompts may contain sensitive information.
            raise LlamaCppError(
                f"llama.cpp request failed ({type(exc).__name__})"
            ) from exc

    # -- health / preflight ------------------------------------------------

    def is_server_up(self) -> bool:
        try:
            r = self._session.get(f"{self.server_url}/health", timeout=5)
            return r.status_code == 200
        except requests.RequestException:
            return False

    def list_models(self) -> list[str]:
        data = self._request("GET", f"{self.host}/models", timeout=10)
        return [m.get("id", "") for m in data.get("data", [])]

    def ensure_ready(self) -> None:
        """Verify the server is up and the configured model is available."""
        if not self.is_server_up():
            raise LlamaCppError(
                "llama.cpp server is not ready. Start it with scripts/local.py."
            )
        available = self.list_models()
        if self.model not in available:
            raise LlamaCppError(
                f"Configured alias '{self.model}' is not loaded in llama.cpp"
            )

    # -- generation --------------------------------------------------------

    def chat(
        self,
        messages: list[dict[str, str]],
        force_json: bool | None = None,
        max_tokens: int | None = None,
        top_p: float = 1.0,
        repeat_penalty: float = 1.0,
        schema: dict | None = None,
    ) -> LLMResponse:
        """Single non-streaming chat completion.

        `max_tokens` overrides the output limit for this call (small for decision
        steps, larger for the final answer) to avoid wasting tokens/time.
        """
        use_json = self.format_json if force_json is None else force_json
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "temperature": self.temperature,
            "top_p": top_p,
            "repeat_penalty": repeat_penalty,
            "max_tokens": int(max_tokens)
            if max_tokens is not None
            else self.max_tokens,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        if schema is not None:
            payload["response_format"] = {"type": "json_object", "schema": schema}
        elif use_json:
            payload["response_format"] = {"type": "json_object"}

        # Count the rendered request, not a character estimate. Never truncate input.
        props = self._request("GET", f"{self.server_url}/props", timeout=10)
        counted = self._request(
            "POST",
            f"{self.host}/chat/completions/input_tokens",
            json=payload,
            timeout=self.request_timeout,
        )
        try:
            capacity = min(
                self.context_length, int(props["default_generation_settings"]["n_ctx"])
            )
            remaining = capacity - int(counted["input_tokens"]) - 128
        except (KeyError, TypeError, ValueError) as exc:
            raise LlamaCppError(
                "llama.cpp lacks the required token-budget endpoints; use b11429"
            ) from exc
        if remaining < 1 or payload["max_tokens"] < 1:
            raise LlamaCppError(
                "Request exceeds llama.cpp context; shorten the supplied conversation/context"
            )
        payload["max_tokens"] = min(payload["max_tokens"], remaining)

        start = time.perf_counter()
        data = self._request(
            "POST",
            f"{self.host}/chat/completions",
            json=payload,
            timeout=self.request_timeout,
        )

        latency = time.perf_counter() - start
        try:
            choice = data["choices"][0]
            content = choice["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("Empty completion")
            if choice.get("finish_reason") == "length":
                raise LlamaCppError(
                    "llama.cpp output hit its token limit; no partial answer accepted"
                )
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LlamaCppError("Invalid llama.cpp chat completion") from exc
        return LLMResponse(
            content=content,
            latency_s=latency,
            prompt_tokens=int((data.get("usage") or {}).get("prompt_tokens", 0)),
            eval_tokens=int((data.get("usage") or {}).get("completion_tokens", 0)),
            raw=data,
        )
