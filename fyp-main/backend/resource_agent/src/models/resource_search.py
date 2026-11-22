"""Normalized contracts for local-first curriculum + DDGS resource search."""
from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class ResourceType(str, Enum):
    any = "any"
    webpage = "webpage"
    video = "video"
    pdf = "pdf"
    book = "book"
    unknown = "unknown"


class Source(str, Enum):
    local = "local"
    web = "web"


ErrorCode = Literal["timeout", "rate_limited", "connection_error", "upstream_error",
                    "configuration_error", "invalid_response", "unavailable"]
RoutingDecision = Literal["local_only", "web_supplement", "web_only"]


class SearchResult(BaseModel):
    title: str
    url: str
    snippet: str = ""
    provider: str
    resource_type: ResourceType = ResourceType.unknown
    language: str = "unknown"
    source: Source
    author_or_channel: str | None = None
    published_date: str | None = None
    relevance_score: float | None = None
    recommendation_reason: str | None = None
    classification_basis: str | None = None
    provider_score: float | None = None
    provider_score_kind: str | None = None


class ProviderError(BaseModel):
    provider: str
    code: ErrorCode
    message: str
    retryable: bool = False
    elapsed_ms: float | None = None


class ProviderSearchOutcome(BaseModel):
    provider: str
    actual_query: str
    results: list[SearchResult] = Field(default_factory=list)
    elapsed_ms: float = 0.0
    warnings: list[str] = Field(default_factory=list)
    error: ProviderError | None = None
    configured_deadline_seconds: float | None = None
    raw_response: Any | None = Field(default=None, exclude=True)

    @property
    def status(self) -> Literal["success", "empty", "failure"]:
        if self.error:
            return "failure"
        return "success" if self.results else "empty"


class ProviderAttempt(BaseModel):
    provider: str
    status: Literal["success", "empty", "failure"]
    elapsed_ms: float
    result_count: int = 0
    configured_deadline_seconds: float | None = None
    error: ProviderError | None = None


class ResourceSearchResponse(BaseModel):
    original_query: str
    actual_queries: dict[str, str]
    results: list[SearchResult]
    routing_decision: RoutingDecision
    routing_reason: str
    providers_attempted: list[ProviderAttempt]
    stage_elapsed_ms: dict[str, float]
    total_elapsed_ms: float
    warnings: list[str]
    errors: list[ProviderError]
