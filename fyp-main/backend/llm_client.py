"""Unified Local Gemma 4 12B LLM Client.

Supports BOTH unified local serving paths for Gemma 4 12B QAT:
1. Shared `inference_gateway.py` priority queue / OpenAI-compatible `llama.cpp`
   server (`LLAMA_CPP_BASE_URL`, default `http://127.0.0.1:8080/v1`, alias `learner-backbone`),
   shared across Pedagogical Agent, LangMem Learner Memory, Resource Agent, Sparky & Quizzes.
2. Direct local Ollama server (`OLLAMA_BASE_URL`, default `http://127.0.0.1:11434`,
   model `gemma4:12b-it-qat`) when running standalone without the gateway.

Strictly local Gemma 4 12B ONLY — zero cloud fallback, zero smaller-model fallback.
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional, Tuple

import requests

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
GEMMA_12B_MODEL = os.getenv("LOCAL_MODEL_NAME", "gemma4:12b-it-qat").strip()
GATEWAY_BASE_URL = os.getenv("LLAMA_CPP_BASE_URL", "http://127.0.0.1:8080/v1").rstrip("/")
GATEWAY_MODEL = os.getenv("LLAMA_CPP_MODEL", "learner-backbone").strip()
GATEWAY_API_KEY = os.getenv("LLAMA_CPP_API_KEY", "").strip()
# Default 4096 keeps 100% of Gemma 4 12B QAT + KV cache inside 8 GB VRAM (set 8192 on 48 GB A6000)
LLM_NUM_CTX = int(os.getenv("LLM_NUM_CTX", "4096"))
LLM_NUM_PREDICT = int(os.getenv("LLM_NUM_PREDICT", "1280"))
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.35"))
LLM_REPEAT_PENALTY = float(os.getenv("LLM_REPEAT_PENALTY", "1.08"))
LLM_TIMEOUT_SEC = int(os.getenv("LLM_TIMEOUT_SEC", "300"))


def _gateway_online(base_url: str = GATEWAY_BASE_URL) -> bool:
    """Fast probe to check if the shared inference_gateway / llama.cpp OpenAI server is reachable."""
    try:
        resp = requests.get(f"{base_url}/models", timeout=1.5)
        return resp.status_code == 200
    except Exception:
        return False


def verify_gemma_12b_available(
    model_name: str = GEMMA_12B_MODEL,
    base_url: str = OLLAMA_BASE_URL,
) -> Dict[str, Any]:
    """Verify either the shared inference gateway (8080/v1) or local Ollama (11434) is online."""
    gateway_up = _gateway_online(GATEWAY_BASE_URL)
    ollama_info: Dict[str, Any] = {
        "ollama_online": False,
        "installed": False,
        "available_models": [],
    }
    try:
        resp = requests.get(f"{base_url}/api/tags", timeout=5)
        resp.raise_for_status()
        models = resp.json().get("models", [])
        names = [m.get("name", "") for m in models]
        installed = any(
            n == model_name or n.startswith(model_name + ":") or model_name in n
            for n in names
        )
        ollama_info = {
            "ollama_online": True,
            "installed": installed,
            "available_models": names,
        }
    except Exception as exc:
        ollama_info["error"] = str(exc)

    return {
        "gateway_online": gateway_up,
        "gateway_url": GATEWAY_BASE_URL,
        "ollama_online": ollama_info["ollama_online"],
        "model": GATEWAY_MODEL if gateway_up else model_name,
        "installed": bool(gateway_up or ollama_info["installed"]),
        "available_models": ollama_info["available_models"],
        "backend": "inference_gateway" if gateway_up else ("ollama" if ollama_info["ollama_online"] else "offline"),
    }


def _call_via_gateway(
    messages: List[Dict[str, str]],
    *,
    temperature: float,
    num_predict: int,
    repeat_penalty: float,
    think: bool,
    timeout: int,
    background: bool = False,
) -> Tuple[str, Dict[str, Any]]:
    headers = {"Content-Type": "application/json"}
    if GATEWAY_API_KEY:
        headers["Authorization"] = f"Bearer {GATEWAY_API_KEY}"
    if background:
        headers["X-BJ-Inference-Priority"] = "background"

    payload: Dict[str, Any] = {
        "model": GATEWAY_MODEL,
        "messages": messages,
        "stream": False,
        "temperature": temperature,
        "top_p": 0.9,
        "max_tokens": num_predict,
        "repeat_penalty": repeat_penalty,
        "chat_template_kwargs": {"enable_thinking": bool(think)},
    }
    t0 = time.perf_counter()
    resp = requests.post(
        f"{GATEWAY_BASE_URL}/chat/completions",
        json=payload,
        headers=headers,
        timeout=timeout,
    )
    resp.raise_for_status()
    data = resp.json()
    choices = data.get("choices") or []
    msg = (choices[0].get("message") or {}) if choices else {}
    content = (msg.get("content") or "").strip()
    total_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    usage = data.get("usage") or {}
    gen_tokens = int(usage.get("completion_tokens") or 0)
    prompt_tokens = int(usage.get("prompt_tokens") or 0)
    timings = data.get("timings") or {}
    tps = round(float(timings.get("predicted_per_second") or 0.0), 2)
    if tps <= 0.0 and gen_tokens > 0 and total_ms > 0:
        tps = round(gen_tokens / (total_ms / 1000.0), 2)
    telemetry = {
        "model": data.get("model") or GATEWAY_MODEL,
        "backend": "inference_gateway",
        "ok": True,
        "total_ms": total_ms,
        "prompt_tokens": prompt_tokens,
        "generated_tokens": gen_tokens,
        "tokens_per_sec": tps,
        "done_reason": (choices[0].get("finish_reason") if choices else None) or "stop",
    }
    return content, telemetry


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
    background: bool = False,
) -> Tuple[str, Dict[str, Any]]:
    """Invoke local Gemma 4 12B via shared inference gateway (preferred) or direct local Ollama."""
    prefer_gateway = os.getenv("PREFER_INFERENCE_GATEWAY", "1").strip().lower() not in ("0", "false", "no")
    if prefer_gateway and _gateway_online(GATEWAY_BASE_URL):
        try:
            return _call_via_gateway(
                messages,
                temperature=temperature,
                num_predict=num_predict,
                repeat_penalty=repeat_penalty,
                think=think,
                timeout=timeout,
                background=background,
            )
        except Exception as gw_exc:
            print(f"[LLM] Gateway call failed ({gw_exc}); falling back to direct local Ollama...", flush=True)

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
            "backend": "ollama",
            "ok": True,
            "total_ms": total_ms,
            "prompt_tokens": int(data.get("prompt_eval_count") or 0),
            "generated_tokens": eval_count,
            "tokens_per_sec": tps,
            "done_reason": data.get("done_reason", "stop"),
        }
        return content, telemetry
    except Exception as exc:
        raise RuntimeError(
            f"Local Gemma 4 12B ({model_name}) call failed (gateway={GATEWAY_BASE_URL}, ollama={OLLAMA_BASE_URL}): {exc}"
        ) from exc
