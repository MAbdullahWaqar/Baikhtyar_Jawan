"""One configuration and inference engine for all prototype generation calls."""

import os

from resource_agent.src.llm.llama_cpp_client import LlamaCppClient

LLAMA_CPP_BASE_URL = os.getenv("LLAMA_CPP_BASE_URL", "http://127.0.0.1:8080/v1")
MODEL_NAME = os.getenv("LLAMA_CPP_MODEL", "learner-backbone")


def generate(
    prompt: str,
    system_prompt: str = "",
    *,
    temperature: float = 0.3,
    max_tokens: int = 2500,
    top_p: float = 1.0,
    repeat_penalty: float = 1.0,
) -> str:
    client = LlamaCppClient(
        model=MODEL_NAME,
        host=LLAMA_CPP_BASE_URL,
        temperature=temperature,
        context_length=int(os.getenv("LLAMA_CPP_CONTEXT_TOKENS", "8192")),
        max_tokens=max_tokens,
        format_json=False,
        request_timeout=int(os.getenv("LLAMA_CPP_TIMEOUT_SECONDS", "180")),
        api_key=os.getenv("LLAMA_CPP_API_KEY"),
    )
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})
    try:
        return client.chat(
            messages, top_p=top_p, repeat_penalty=repeat_penalty
        ).content.strip()
    finally:
        client._session.close()
