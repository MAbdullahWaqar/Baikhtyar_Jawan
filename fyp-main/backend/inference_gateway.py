"""Schedule calls from the app and memory worker on one local llama.cpp slot."""

from collections import deque
from contextlib import contextmanager
import logging
import os
from pathlib import Path
from threading import Condition
from time import monotonic

from dotenv import load_dotenv
from flask import Flask, Response, jsonify, request
import requests

from baikhtyar_memory.config import inference_timeout


PRIORITY_HEADER = "X-BJ-Inference-Priority"


class QueueBusy(RuntimeError):
    pass


class InferenceQueue:
    def __init__(self, *, foreground_burst: int = 4, max_pending: int = 16, max_background: int = 2):
        self._condition = Condition()
        self._interactive = deque()
        self._background = deque()
        self._active = False
        self._foreground_streak = 0
        self._foreground_burst = foreground_burst
        self._max_pending = max_pending
        self._max_background = max_background

    def _next_queue(self):
        if self._background and (
            not self._interactive or self._foreground_streak >= self._foreground_burst
        ):
            return self._background
        return self._interactive

    @contextmanager
    def slot(self, *, background: bool, timeout: float):
        queue = self._background if background else self._interactive
        ticket = object()
        deadline = monotonic() + timeout
        with self._condition:
            if len(queue) >= (self._max_background if background else self._max_pending):
                raise QueueBusy("The local model queue is full.")
            queue.append(ticket)
            try:
                while self._active or self._next_queue()[0] is not ticket:
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        raise QueueBusy("Timed out waiting for the local model.")
                    self._condition.wait(remaining)
                if monotonic() >= deadline:
                    raise QueueBusy("Timed out waiting for the local model.")
            except BaseException:
                queue.remove(ticket)
                self._condition.notify_all()
                raise
            queue.popleft()
            self._active = True
            if background or not self._background:
                self._foreground_streak = 0
            else:
                self._foreground_streak += 1
        try:
            yield
        finally:
            with self._condition:
                self._active = False
                self._condition.notify_all()


def create_app(
    upstream: str,
    *,
    client_timeout: int = 180,
    background_timeout: int | None = None,
    upstream_model: str | None = None,
    default_n_ctx: int = 4096,
) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
    scheduler = InferenceQueue()
    queue_timeout = max(1, client_timeout // 3)
    generation_timeout = max(1, client_timeout - queue_timeout - 5)
    background_generation = min(generation_timeout, max(1, queue_timeout - 5))
    # The two background producers can wait across a foreground burst. Their
    # client deadline includes that wait, while their model calls stay short.
    background_wait = max(1, (background_timeout or client_timeout * 8) - background_generation - 5)
    rewrite_model = (upstream_model or "").strip() or None
    if rewrite_model:
        from ollama_compat import StructuredToolCalls, adapt_completion

    def _estimate_input_tokens(payload: dict) -> int:
        total_chars = len(str(payload.get("messages", ""))) + len(str(payload.get("tools", "")))
        return max(1, total_chars // 4)

    def proxy(path, *, payload=None, timeout=10):
        headers = {}
        if authorization := request.headers.get("Authorization"):
            headers["Authorization"] = authorization
        send_payload = payload
        structured_tools = None
        if path == "/v1/chat/completions" and rewrite_model:
            send_payload = adapt_completion(payload, rewrite_model)
            if (request.headers.get(PRIORITY_HEADER) == "background" and payload.get("tools")
                    and payload.get("tool_choice") != "none"):
                structured_tools = StructuredToolCalls(payload)
                send_payload = structured_tools.request(send_payload)
        try:
            with requests.Session() as session:
                session.trust_env = False
                response = session.request(
                    request.method, f"{upstream}{path}", headers=headers, json=send_payload,
                    timeout=(3, timeout), allow_redirects=False,
                )
            # Graceful compatibility when upstream is local Ollama (11434) instead of llama-server (8081)
            if response.status_code == 404:
                if path == "/props":
                    return jsonify({"default_generation_settings": {"n_ctx": default_n_ctx}}), 200
                if path == "/health":
                    return jsonify({"status": "ok", "upstream": "ollama"}), 200
                if path == "/v1/chat/completions/input_tokens" and isinstance(payload, dict):
                    return jsonify({"input_tokens": _estimate_input_tokens(payload)}), 200
            if structured_tools and response.ok:
                try:
                    return jsonify(structured_tools.response(response.json()))
                except (KeyError, TypeError, ValueError):
                    return jsonify(error={"message": "The model returned invalid tool arguments.",
                                          "code": "invalid_tool_arguments"}), 502
            return Response(
                response.content, status=response.status_code,
                content_type=response.headers.get("Content-Type", "application/json"),
            )
        except requests.Timeout:
            return jsonify(error={"message": "The local model timed out.", "code": "timeout"}), 504
        except requests.RequestException:
            return jsonify(error={"message": "The local model is unavailable.", "code": "unavailable"}), 503

    @app.get("/health")
    @app.get("/props")
    @app.get("/v1/models")
    def inspect_model():
        return proxy(request.path)

    @app.post("/v1/chat/completions/input_tokens")
    def count_tokens():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify(error={"message": "A JSON request body is required."}), 400
        return proxy(request.path, payload=payload)

    @app.post("/v1/chat/completions")
    def complete():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or payload.get("stream"):
            return jsonify(error={"message": "A non-streaming JSON completion is required."}), 400
        background = request.headers.get(PRIORITY_HEADER) == "background"
        queued_at = monotonic()
        try:
            with scheduler.slot(background=background, timeout=background_wait if background else queue_timeout):
                started_at = monotonic()
                result = proxy(request.path, payload=payload,
                               timeout=background_generation if background else generation_timeout)
                app.logger.info(
                    "Model request %s: wait=%.2fs running=%.2fs",
                    "background" if background else "interactive",
                    started_at - queued_at, monotonic() - started_at,
                )
                return result
        except QueueBusy as exc:
            return jsonify(error={"message": str(exc), "code": "queue_busy"}), 429, {"Retry-After": "1"}

    return app


if __name__ == "__main__":
    load_dotenv(Path(__file__).with_name(".env"))
    logging.basicConfig(level=logging.INFO)
    gateway = create_app(
        os.getenv("BJ_LLAMA_UPSTREAM_URL", "http://127.0.0.1:8081").rstrip("/"),
        client_timeout=inference_timeout(),
        background_timeout=inference_timeout(background=True),
        upstream_model=os.getenv("BJ_UPSTREAM_MODEL") or None,
        default_n_ctx=int(os.getenv("LLM_NUM_CTX", os.getenv("LLAMA_CPP_CONTEXT_TOKENS", "4096"))),
    )
    gateway.run(host="127.0.0.1", port=int(os.getenv("BJ_GATEWAY_PORT", "8080")), threaded=True, use_reloader=False)
