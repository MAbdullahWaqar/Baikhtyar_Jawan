"""Explicit configuration: no hosted model calls or implicit model downloads."""

import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, SecretStr


def inference_timeout(*, background=False):
    foreground = int(os.getenv("LLAMA_CPP_TIMEOUT_SECONDS", "180"))
    if background:
        return int(os.getenv("LLAMA_CPP_BACKGROUND_TIMEOUT_SECONDS", str(foreground * 8)))
    return foreground


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    database_url: SecretStr
    embedding_cache: Path
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_revision: str = "d13954661f83248295ba75c1ed411eef3b7b936e"
    embedding_dimensions: int = Field(default=384, ge=1)
    llama_url: str = "http://127.0.0.1:8080/v1"
    llama_model: str = "learner-backbone"
    llama_api_key: SecretStr = SecretStr("local-only")
    max_output_tokens: int = Field(default=2048, ge=1)
    context_tokens: int = Field(default=8192, ge=1)
    context_safety_tokens: int = Field(default=128, ge=0)
    model_timeout_seconds: float = Field(default=180, gt=0)
    history_char_budget: int = Field(default=8000, ge=1)
    history_interactions: int = Field(default=20, ge=1, le=100)
    recall_limit: int = Field(default=8, ge=4, le=20)
    retrieval_limit: int = Field(default=5, ge=1, le=20)
    min_similarity: float = Field(default=0.3, ge=-1, le=1)
    max_attempts: int = Field(default=3, ge=1, le=10)
    retry_seconds: float = Field(default=5, gt=0)
    poll_seconds: float = Field(default=1, gt=0)

    @classmethod
    def from_env(cls):
        names = {
            "database_url": "BJ_MEMORY_DATABASE_URL",
            "embedding_cache": "BJ_MEMORY_EMBEDDING_CACHE",
            "embedding_model": "BJ_MEMORY_EMBEDDING_MODEL",
            "embedding_revision": "BJ_MEMORY_EMBEDDING_REVISION",
            "embedding_dimensions": "BJ_MEMORY_EMBEDDING_DIMENSIONS",
            "llama_url": "BJ_MEMORY_LLAMA_URL",
            "llama_model": "BJ_MEMORY_LLAMA_MODEL",
            "llama_api_key": "BJ_MEMORY_LLAMA_API_KEY",
            "history_char_budget": "BJ_MEMORY_HISTORY_CHAR_BUDGET",
            "context_tokens": "BJ_MEMORY_CONTEXT_TOKENS",
            "max_output_tokens": "BJ_MEMORY_MAX_OUTPUT_TOKENS",
            "context_safety_tokens": "BJ_MEMORY_CONTEXT_SAFETY_TOKENS",
            "model_timeout_seconds": "BJ_MEMORY_MODEL_TIMEOUT_SECONDS",
        }
        values = {key: os.environ[name] for key, name in names.items() if name in os.environ}
        # Shared project configuration; memory-specific overrides remain supported.
        for key, name in {
            "llama_url": "LLAMA_CPP_BASE_URL", "llama_model": "LLAMA_CPP_MODEL",
            "llama_api_key": "LLAMA_CPP_API_KEY", "context_tokens": "LLAMA_CPP_CONTEXT_TOKENS",
        }.items():
            if key not in values and name in os.environ:
                values[key] = os.environ[name]
        values.setdefault("model_timeout_seconds", inference_timeout(background=True))
        return cls(**values)
