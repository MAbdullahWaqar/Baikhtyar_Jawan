"""Local Gemma 4 12B LLM Client (Ollama).

Strictly uses ONLY the locally downloaded Gemma 4 12B model (`gemma4:12b-it-qat`
by default) for all pedagogical response generation. No cloud fallback, no smaller
model fallback.
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional, Tuple

import requests

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
GEMMA_12B_MODEL = os.getenv("LOCAL_MODEL_NAME", "gemma4:12b-it-qat").strip()
# Default 4096 keeps 100% of Gemma 4 12B QAT + KV cache inside 8 GB VRAM (set 8192 on 48 GB Pegasus A6000)
LLM_NUM_CTX = int(os.getenv("LLM_NUM_CTX", "4096"))
LLM_NUM_PREDICT = int(os.getenv("LLM_NUM_PREDICT", "1280"))
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.35"))
LLM_REPEAT_PENALTY = float(os.getenv("LLM_REPEAT_PENALTY", "1.08"))
LLM_TIMEOUT_SEC = int(os.getenv("LLM_TIMEOUT_SEC", "300"))


def verify_gemma_12b_available(
    model_name: str = GEMMA_12B_MODEL,
    base_url: str = OLLAMA_BASE_URL,
) -> Dict[str, Any]:
    """Verify Ollama is reachable and the exact Gemma 4 12B model is installed locally."""
    try:
        resp = requests.get(f"{base_url}/api/tags", timeout=10)
        resp.raise_for_status()
        models = resp.json().get("models", [])
        names = [m.get("name", "") for m in models]
        installed = any(
            n == model_name or n.startswith(model_name + ":") or model_name in n
            for n in names
        )
        return {
            "ollama_online": True,
            "model": model_name,
            "installed": installed,
            "available_models": names,
        }
    except Exception as exc:
        return {
            "ollama_online": False,
            "model": model_name,
            "installed": False,
            "error": str(exc),
        }


def call_gemma_12b(
    messages: List[Dict[str, str]],
    *,
    model_name: str = GEMMA_12B_MODEL,
    temperature: float = LLM_TEMPERATURE,
    num_ctx: int = LLM_NUM_CTX,
    num_predict: int = LLM_NUM_PREDICT,
    repeat_penalty: float = LLM_REPEAT_PENALTY,
    think: bool = False,
    timeout: int = LLM_TIMEOUT_SEC,
) -> Tuple[str, Dict[str, Any]]:
    """Invoke local Gemma 4 12B via Ollama `/api/chat` and return (response_text, telemetry)."""
    payload: Dict[str, Any] = {
        "model": model_name,
        "messages": messages,
        "stream": False,
        "think": think,
        "options": {
            "temperature": temperature,
            "top_p": 0.9,
            "repeat_penalty": repeat_penalty,
            "num_ctx": num_ctx,
            "num_predict": num_predict,
        },
    }
    t0 = time.perf_counter()
    try:
        resp = requests.post(f"{OLLAMA_BASE_URL}/api/chat", json=payload, timeout=timeout)
        # If older Ollama rejects `think` parameter, retry cleanly without it
        if resp.status_code == 400 and "think" in resp.text.lower():
            payload.pop("think", None)
            resp = requests.post(f"{OLLAMA_BASE_URL}/api/chat", json=payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        msg = data.get("message") or {}
        content = (msg.get("content") or "").strip()
        total_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        eval_count = int(data.get("eval_count") or 0)
        eval_ns = int(data.get("eval_duration") or 0)
        tps = round(eval_count / (eval_ns / 1e9), 2) if eval_ns > 0 else 0.0
        telemetry = {
            "model": model_name,
            "ok": True,
            "total_ms": total_ms,
            "prompt_tokens": int(data.get("prompt_eval_count") or 0),
            "generated_tokens": eval_count,
            "tokens_per_sec": tps,
            "done_reason": data.get("done_reason", "stop"),
        }
        return content, telemetry
    except Exception as exc:
        total_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        raise RuntimeError(
            f"Local Gemma 4 12B ({model_name}) call failed at {OLLAMA_BASE_URL}: {exc}"
        ) from exc
