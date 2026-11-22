"""Local Qwen adapter; no downloads, cloud fallback, or shared server changes."""
from __future__ import annotations

import time
from urllib.parse import urlsplit
import requests

from .llama_cpp_client import LLMResponse


class QwenError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, config):
        self.config = config
        parsed = urlsplit(config.ollama_host)
        if parsed.scheme != "http" or parsed.hostname not in ("localhost", "127.0.0.1", "::1") or parsed.username or parsed.password:
            raise ValueError("Qwen endpoint must be a local HTTP Ollama server")
        self.endpoint = config.ollama_host.rstrip("/") + "/api/chat"

    def chat(self, messages, schema):
        cfg = self.config
        payload = {"model": cfg.model, "messages": messages, "stream": False,
                   "think": False, "format": schema, "keep_alive": "5m",
                   "options": {"temperature": 0, "seed": 42, "num_ctx": cfg.context_length,
                               "num_predict": cfg.max_tokens, "top_p": 1, "repeat_penalty": 1}}
        started = time.perf_counter()
        try:
            # A per-call session avoids shared mutable HTTP state across learner requests.
            with requests.Session() as session:
                session.trust_env = False  # local inference must not traverse an HTTP proxy
                response = session.post(self.endpoint, json=payload, timeout=cfg.llm_timeout)
                response.raise_for_status()
                data = response.json()
            if data.get("done_reason") == "length":
                raise QwenError("Qwen output limit reached")
            content = data["message"]["content"]
            if not isinstance(content, str) or not content.strip() or not data.get("done"):
                raise ValueError("Incomplete output")
            return LLMResponse(content=content, latency_s=time.perf_counter() - started,
                               prompt_tokens=int(data.get("prompt_eval_count", 0)),
                               eval_tokens=int(data.get("eval_count", 0)))
        except QwenError:
            raise
        except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError) as exc:
            # Do not expose response bodies, keys, or request contents in errors.
            raise QwenError(f"Local Qwen unavailable or invalid response ({type(exc).__name__})") from exc
