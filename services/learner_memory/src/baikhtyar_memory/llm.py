"""Local llama.cpp client; the protocol bridge is shared with the experiment."""

from contextlib import asynccontextmanager, contextmanager

import httpx
from langchain_core.utils.function_calling import convert_to_openai_tool
from langchain_openai import ChatOpenAI
from pydantic import Field

from .config import Settings
from .errors import ContextBudgetExceeded


class _CapacityAbort(BaseException):
    """Internal control signal, not a model/schema error for Trustcall to repair."""


@contextmanager
def capacity_control():
    """Keep preflight failures out of Trustcall's catch-Exception repair prompts.

    Convert the signal back to the public operational error at the LangMem boundary.
    No generated output, fact or memory is inspected/rewritten by this adapter.
    """
    try:
        yield
    except _CapacityAbort:
        raise ContextBudgetExceeded("Full model request exceeds the available context") from None


class LlamaContextGuard:
    """Count the exact chat request with the loaded model, including tools and recalls."""

    def __init__(self, settings: Settings, sync_client, async_client, *, internal_control=False):
        self.settings = settings
        self.sync_client, self.async_client = sync_client, async_client
        self.base = settings.llama_url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {settings.llama_api_key.get_secret_value()}"}
        self.internal_control = internal_control

    def for_memory(self):
        # A private per-manager copy avoids relying on ContextVars that graph nodes
        # may replace, or changing the behavior of concurrent public model callers.
        return type(self)(self.settings, self.sync_client, self.async_client, internal_control=True)

    def body(self, payload):
        body = dict(payload)
        body.update(body.pop("extra_body", {}) or {})
        return body

    def validate(self, properties, count, payload):
        available = min(self.settings.context_tokens, int(properties["default_generation_settings"]["n_ctx"]))
        reserve = int(
            payload.get("max_completion_tokens")
            or payload.get("max_tokens")
            or self.settings.max_output_tokens
        )
        if int(count["input_tokens"]) + reserve + self.settings.context_safety_tokens > available:
            if self.internal_control:
                raise _CapacityAbort()
            raise ContextBudgetExceeded("Full model request exceeds the available context")

    async def acheck(self, payload):
        props = await self.async_client.get(self.base.removesuffix("/v1") + "/props", headers=self.headers)
        props.raise_for_status()
        count = await self.async_client.post(
            self.base + "/chat/completions/input_tokens", json=self.body(payload), headers=self.headers
        )
        count.raise_for_status()
        self.validate(props.json(), count.json(), payload)

    def check(self, payload):
        props = self.sync_client.get(self.base.removesuffix("/v1") + "/props", headers=self.headers)
        props.raise_for_status()
        count = self.sync_client.post(
            self.base + "/chat/completions/input_tokens", json=self.body(payload), headers=self.headers
        )
        count.raise_for_status()
        self.validate(props.json(), count.json(), payload)


class LlamaCppChat(ChatOpenAI):
    """Preserve named tool selection on the pinned b11429 server protocol."""

    context_guard: LlamaContextGuard | None = Field(default=None, exclude=True)

    async def ainvoke(self, input, config=None, *, stop=None, **kwargs):
        if self.context_guard is not None and self.context_guard.internal_control:
            # Abort before ChatModel.agenerate's exception/result handling as well
            # as before Trustcall's repair loop. No inference has begun here.
            await self.context_guard.acheck(self._get_request_payload(input, stop=stop, **kwargs))
        return await super().ainvoke(input, config, stop=stop, **kwargs)

    def invoke(self, input, config=None, *, stop=None, **kwargs):
        if self.context_guard is not None and self.context_guard.internal_control:
            self.context_guard.check(self._get_request_payload(input, stop=stop, **kwargs))
        return super().invoke(input, config, stop=stop, **kwargs)

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        if self.context_guard is not None and not self.context_guard.internal_control:
            await self.context_guard.acheck(self._get_request_payload(messages, stop=stop, **kwargs))
        return await super()._agenerate(messages, stop=stop, run_manager=run_manager, **kwargs)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if self.context_guard is not None and not self.context_guard.internal_control:
            self.context_guard.check(self._get_request_payload(messages, stop=stop, **kwargs))
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        if isinstance(tool_choice, str) and tool_choice not in ("auto", "none", "any", "required"):
            tools = [convert_to_openai_tool(tool) for tool in tools]
            tools = [tool for tool in tools if tool["function"]["name"] == tool_choice]
            if len(tools) != 1:
                raise ValueError("Named tool choice must match exactly one provided tool")
            tool_choice = "required"
        return super().bind_tools(tools, tool_choice=tool_choice, **kwargs)


@asynccontextmanager
async def local_chat_model(settings: Settings):
    """Connect to an already running server; never launch or download a model."""
    options = {
        "trust_env": False,
        "timeout": settings.model_timeout_seconds,
        "headers": {"X-BJ-Inference-Priority": "background"},
    }
    with httpx.Client(**options) as sync_client:
        async with httpx.AsyncClient(**options) as async_client:
            yield LlamaCppChat(
                model=settings.llama_model,
                base_url=settings.llama_url.rstrip("/"),
                api_key=settings.llama_api_key.get_secret_value(),
                temperature=0,
                max_tokens=settings.max_output_tokens,
                timeout=settings.model_timeout_seconds,
                max_retries=0,
                use_responses_api=False,
                http_client=sync_client,
                http_async_client=async_client,
                default_headers=options["headers"],
                extra_body={"chat_template_kwargs": {"enable_thinking": False}},
                context_guard=LlamaContextGuard(settings, sync_client, async_client),
            )
