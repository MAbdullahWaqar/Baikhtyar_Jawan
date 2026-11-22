"""DDGS (ddgs==9.16.1) behind a small provider interface.

DDGS is synchronous, so each search runs in a worker thread under an overall
asyncio deadline. Cancelling the wrapper after the deadline does NOT stop the
worker thread; it finishes (bounded by the per-request HTTP timeout) in the
background and its result is discarded.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Coroutine, TypeVar

from ..models.resource_search import (ProviderError, ProviderSearchOutcome, ResourceType,
                                      SearchResult, Source)
from ..utils.resource_search_config import ResourceSearchSettings, load_resource_search_settings
from .resource_ranking import infer_language, infer_type

T = TypeVar("T")
DISABLED_BACKENDS = frozenset({"google"})


class SearchProvider(ABC):
    name: str

    @abstractmethod
    async def search(self, query: str, limit: int, language: str | None = None,
                     resource_type: ResourceType = ResourceType.any) -> ProviderSearchOutcome:
        """Return normalized results in provider order; never raise for provider failures."""


class DDGSConfigurationError(ValueError):
    pass


def enabled_text_backends() -> set[str]:
    from ddgs.engines import ENGINES
    return set(ENGINES["text"]) - DISABLED_BACKENDS


def validate_backend(backend: str) -> None:
    """DDGS silently falls back to 'auto' for unknown names, so reject them here."""
    requested = {name.strip() for name in (backend or "").split(",") if name.strip()}
    if not requested:
        raise DDGSConfigurationError("DDGS_BACKEND is empty.")
    if requested & {"auto", "all"} and len(requested) > 1:
        raise DDGSConfigurationError("Use 'auto' on its own, not mixed with named backends.")
    enabled = enabled_text_backends()
    invalid = requested - enabled - {"auto", "all"}
    if invalid:
        raise DDGSConfigurationError(
            f"Disabled or unknown DDGS backend(s): {', '.join(sorted(invalid))}. "
            f"Enabled: {', '.join(sorted(enabled))}.")


def _classify(exc: Exception) -> tuple[str, bool]:
    from ddgs.exceptions import RatelimitException, TimeoutException
    text = str(exc).casefold()
    if isinstance(exc, RatelimitException) or "ratelimit" in text or "rate limit" in text or "429" in text:
        return "rate_limited", True
    if isinstance(exc, (TimeoutException, TimeoutError)) or "timed out" in text or "timeout" in text:
        return "timeout", True
    if isinstance(exc, ConnectionError) or any(s in text for s in (
            "connect", "dns", "resolve", "unreachable", "error sending request", "ssl", "tls")):
        return "connection_error", True
    return "upstream_error", True


class DDGSProvider(SearchProvider):
    name = "ddgs"

    def __init__(self, backend: str = "auto", region: str = "us-en",
                 http_timeout_seconds: int = 8, overall_deadline_seconds: float = 15.0):
        self.backend = backend
        self.region = region
        self.http_timeout_seconds = http_timeout_seconds
        self.overall_deadline_seconds = overall_deadline_seconds

    @classmethod
    def from_settings(cls, settings: ResourceSearchSettings | None = None) -> "DDGSProvider":
        s = settings or load_resource_search_settings()
        return cls(s.ddgs_backend, s.ddgs_region, s.ddgs_http_timeout_seconds,
                   s.ddgs_overall_deadline_seconds)

    def _sync_search(self, query: str, limit: int) -> list[dict[str, Any]]:
        from ddgs import DDGS
        return DDGS(timeout=self.http_timeout_seconds).text(
            query, region=self.region, max_results=limit, backend=self.backend)

    async def search(self, query: str, limit: int, language: str | None = None,
                     resource_type: ResourceType = ResourceType.any) -> ProviderSearchOutcome:
        started = time.perf_counter()
        warnings: list[str] = []
        if language:
            warnings.append(f"DDGS searches region '{self.region}'; language '{language}' "
                            "is only applied afterwards where it is detectable.")
        if resource_type != ResourceType.any:
            warnings.append(f"DDGS text search cannot enforce resource_type={resource_type.value}; "
                            "it is filtered after retrieval.")

        def outcome(results=(), error=None, raw=None):
            elapsed = (time.perf_counter() - started) * 1000
            if error:
                error = ProviderError(provider=self.name, code=error[0], message=error[1],
                                      retryable=error[2], elapsed_ms=round(elapsed, 3))
            return ProviderSearchOutcome(provider=self.name, actual_query=query, results=list(results),
                                         elapsed_ms=round(elapsed, 3), warnings=warnings, error=error,
                                         configured_deadline_seconds=self.overall_deadline_seconds,
                                         raw_response=raw)

        try:
            validate_backend(self.backend)
            rows = await asyncio.wait_for(asyncio.to_thread(self._sync_search, query, limit),
                                          timeout=self.overall_deadline_seconds)
        except ImportError as exc:
            return outcome(error=("unavailable", f"ddgs is not installed: {exc}", False))
        except DDGSConfigurationError as exc:
            return outcome(error=("configuration_error", str(exc), False))
        except TimeoutError as exc:
            if time.perf_counter() - started < self.overall_deadline_seconds:
                return outcome(error=("timeout", f"DDGS HTTP request timed out: {exc}"[:500], True))
            warnings.append("The overall deadline elapsed; the DDGS worker thread may still be "
                            "running in the background and its result will be discarded.")
            return outcome(error=("timeout", f"DDGS exceeded the {self.overall_deadline_seconds}s "
                                             "overall deadline.", True))
        except Exception as exc:  # DDGS raises engine-specific exception types.
            if "no results found" in str(exc).casefold():
                warnings.append("DDGS reported no results. Engines also answer this way when they "
                                "silently block scraping, so this can be a soft rate limit.")
                return outcome(raw=[])
            code, retryable = _classify(exc)
            return outcome(error=(code, f"DDGS search failed: {type(exc).__name__}: {exc}"[:500], retryable))
        if not isinstance(rows, list):
            return outcome(error=("invalid_response",
                                  f"Invalid DDGS response: expected a list, got {type(rows).__name__}", False))

        results, skipped = self._normalize(rows, resource_type)
        if skipped:
            warnings.append(f"Skipped {skipped} DDGS row(s) without a usable title/href.")
        return outcome(results[:limit], raw=rows)

    def _normalize(self, rows: list[Any], requested: ResourceType) -> tuple[list[SearchResult], int]:
        results, skipped = [], 0
        for row in rows:
            title = row.get("title") if isinstance(row, dict) else None
            url = row.get("href") if isinstance(row, dict) else None
            if not isinstance(title, str) or not title.strip() or not isinstance(url, str) or not url.strip():
                skipped += 1
                continue
            snippet = str(row.get("body") or "")
            rtype, type_basis = infer_type(url, title)
            if requested != ResourceType.any and rtype != requested:
                continue
            language, language_basis = infer_language(f"{title} {snippet}")
            results.append(SearchResult(
                title=title.strip(), url=url.strip(), snippet=snippet, provider=self.name,
                resource_type=rtype, language=language, source=Source.web,
                classification_basis=f"{type_basis};{language_basis}"))
        return results, skipped


def run_sync(coro: Coroutine[Any, Any, T]) -> T:
    """Run a coroutine from sync code, even if this thread already has a running loop."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


@dataclass
class WebSearchResponse:
    """Same surface as TavilySearchResponse, which WebResourceSearch consumes."""
    query: str
    rows: list[dict[str, Any]] = field(default_factory=list)
    latency_s: float = 0.0
    error: str | None = None

    def as_dicts(self) -> list[dict[str, Any]]:
        return list(self.rows)


class DDGSSearchTool:
    """Sync DDGS tool for the Qwen controller's `search_web` action."""

    def __init__(self, provider: SearchProvider | None = None):
        self.provider = provider or DDGSProvider.from_settings()

    def search(self, query: str, max_results: int = 5, **_: Any) -> WebSearchResponse:
        result = run_sync(self.provider.search(query, max_results))
        rows = [{"title": r.title, "url": r.url, "content": r.snippet, "score": None,
                 "source": r.provider} for r in result.results]
        error = f"ddgs_{result.error.code}" if result.error else None
        return WebSearchResponse(query, rows, result.elapsed_ms / 1000, error)
