"""DDGS (ddgs==9.16.1) behind a small provider interface.

DDGS is synchronous, so each search runs in a worker thread under an overall
asyncio deadline. Cancelling the wrapper after the deadline does NOT stop the
worker thread; it finishes (bounded by the per-request HTTP timeout) in the
background and its result is discarded.

Free search engines block automated traffic (HTTP 429/403, or DuckDuckGo's 202
challenge page). DDGS hides those refusals as "no results" and keeps asking the
same engine on every query, so this wrapper adds three things:
  * it records each upstream engine's HTTP status and reports a real
    `rate_limited` failure when every web engine refused us;
  * an engine cooldown shared by every provider instance: an engine that
    refused us is skipped for a while (like SearXNG's engine suspension);
  * a Yahoo parser that reads both of Yahoo's result-page layouts.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import random
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Coroutine, TypeVar
from urllib.parse import urlsplit

from ..models.resource_search import (ProviderError, ProviderSearchOutcome, ResourceType,
                                      SearchResult, Source)
from ..utils.resource_search_config import ResourceSearchSettings, load_resource_search_settings
from .resource_ranking import infer_language, infer_type

T = TypeVar("T")
DISABLED_BACKENDS = frozenset({"google"})

# Statuses that upstream engines use to refuse automated traffic: 429 too many
# requests, 403 forbidden, 202 DuckDuckGo's anomaly/challenge page.
BLOCKING_STATUSES = frozenset({202, 403, 429})
CHALLENGE_STATUSES = frozenset({202})
# Encyclopedia lookups return at most one title match, so their normal answer
# says nothing about whether web engines are blocking us.
KNOWLEDGE_ENGINES = frozenset({"wikipedia", "grokipedia"})
# The type filter runs after retrieval, so fetch a larger pool for typed requests.
TYPED_CANDIDATE_MULTIPLIER = 4
MAX_CANDIDATES = 20
# Yahoo serves this error page with HTTP 200 when its upstream fails.
YAHOO_TEMPORARY_ERROR = "We had temporary problems searching"
YAHOO_ITEMS_XPATH = "//div[contains(@class, 'relsrch')] | //section[contains(@class, 'algo-sr')]"


class SearchProvider(ABC):
    name: str

    @abstractmethod
    async def search(self, query: str, limit: int, language: str | None = None,
                     resource_type: ResourceType = ResourceType.any) -> ProviderSearchOutcome:
        """Return normalized results in provider order; never raise for provider failures."""


class DDGSConfigurationError(ValueError):
    pass


class AllEnginesCoolingDown(RuntimeError):
    pass


def enabled_text_backends() -> set[str]:
    from ddgs.engines import ENGINES
    return set(ENGINES["text"]) - DISABLED_BACKENDS


def _names(value: str) -> set[str]:
    return {name.strip() for name in (value or "").split(",") if name.strip()}


def validate_backend(backend: str, excluded: set[str] | frozenset[str] = frozenset()) -> None:
    """DDGS silently falls back to 'auto' for unknown names, so reject them here."""
    requested = _names(backend)
    if not requested:
        raise DDGSConfigurationError("DDGS_BACKEND is empty.")
    if requested & {"auto", "all"} and len(requested) > 1:
        raise DDGSConfigurationError("Use 'auto' on its own, not mixed with named backends.")
    enabled = enabled_text_backends()
    invalid = (requested | set(excluded)) - enabled - {"auto", "all"}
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


def is_usable_url(url: str) -> bool:
    """An http(s) link with a real host (some engines return 'http:///go/...' redirects)."""
    parts = urlsplit((url or "").strip())
    return parts.scheme in ("http", "https") and bool(parts.hostname)


class EngineCooldown:
    """Remember which DDGS engines refused us and skip them for a while.

    A 200 answer clears the pause; a challenge page (202) pauses the engine for
    `challenge_seconds`; 429/403 and timeouts pause it for `block_seconds`.
    """

    def __init__(self, block_seconds: float = 60, challenge_seconds: float = 600,
                 clock: Callable[[], float] = time.monotonic):
        self.block_seconds = block_seconds
        self.challenge_seconds = challenge_seconds
        self.clock = clock
        self._until: dict[str, float] = {}
        self._reason: dict[str, str] = {}
        self._lock = threading.Lock()

    def suspended(self) -> dict[str, dict[str, Any]]:
        now = self.clock()
        with self._lock:
            return {engine: {"reason": self._reason[engine], "seconds_left": round(until - now, 1)}
                    for engine, until in self._until.items() if until > now}

    def update(self, per_engine: dict[str, list]) -> None:
        now = self.clock()
        with self._lock:
            for engine, statuses in per_engine.items():
                if 200 in statuses:
                    self._until.pop(engine, None)
                    self._reason.pop(engine, None)
                    continue
                if any(s in CHALLENGE_STATUSES for s in statuses):
                    seconds, reason = self.challenge_seconds, "challenge page"
                elif any(s in BLOCKING_STATUSES for s in statuses):
                    seconds, reason = self.block_seconds, "rate limited or denied"
                elif any(isinstance(s, str) and "timeout" in s.casefold() for s in statuses):
                    seconds, reason = self.block_seconds, "timed out"
                else:
                    continue  # e.g. Yahoo's temporary error page: not a block
                if seconds > 0:
                    self._until[engine] = now + seconds
                    self._reason[engine] = f"{reason} ({', '.join(map(str, statuses))})"


_shared_cooldown = EngineCooldown()


def shared_cooldown(block_seconds: float, challenge_seconds: float) -> EngineCooldown:
    """One cooldown for the whole process: a fresh provider is built per request."""
    _shared_cooldown.block_seconds = block_seconds
    _shared_cooldown.challenge_seconds = challenge_seconds
    return _shared_cooldown


def parse_yahoo_results(tree: Any) -> list[tuple[str, str, str]]:
    """Read (title, href, body) from either Yahoo result-page layout.

    DDGS 9.16.1 only reads `div.relsrch`; Yahoo's other layout wraps results in
    `section.algo-sr`, which DDGS reports as "no results".
    """
    rows = []
    for item in tree.xpath(YAHOO_ITEMS_XPATH):
        links = item.xpath(".//div[contains(@class, 'Title')]//a[@href]")
        if not links:
            continue
        link = links[0]
        title = link.get("aria-label") or " ".join(
            "".join(item.xpath(".//div[contains(@class, 'Title')]//h3//text()")).split())
        body = " ".join("".join(item.xpath(".//div[contains(@class, 'Text')]//text()")).split())
        rows.append((title, link.get("href", ""), body))
    return rows


def yahoo_both_layouts_class() -> type:
    from ddgs.engines.yahoo import Yahoo
    from ddgs.results import TextResult

    class YahooBothLayouts(Yahoo):
        def extract_results(self, html_text: str) -> list:
            tree = self.extract_tree(self.pre_process_html(html_text))
            return [TextResult(title=t, href=h, body=b) for t, h, b in parse_yahoo_results(tree)]

    return YahooBothLayouts


_diagnostics = threading.local()


class DDGSProvider(SearchProvider):
    name = "ddgs"

    def __init__(self, backend: str = "auto", region: str = "us-en",
                 http_timeout_seconds: int = 8, overall_deadline_seconds: float = 15.0,
                 exclude_backends: str = "", cooldown: EngineCooldown | None = None):
        self.backend = backend
        self.region = region
        self.http_timeout_seconds = http_timeout_seconds
        self.overall_deadline_seconds = overall_deadline_seconds
        self.exclude_backends = _names(exclude_backends)
        self.cooldown = cooldown or EngineCooldown()

    @classmethod
    def from_settings(cls, settings: ResourceSearchSettings | None = None) -> "DDGSProvider":
        s = settings or load_resource_search_settings()
        return cls(s.ddgs_backend, s.ddgs_region, s.ddgs_http_timeout_seconds,
                   s.ddgs_overall_deadline_seconds, s.ddgs_exclude_backends,
                   shared_cooldown(s.ddgs_cooldown_seconds, s.ddgs_challenge_cooldown_seconds))

    def resolve_backend(self, enabled: list[str], cooling: set[str] | None = None) -> str:
        """Apply exclusions and cooldowns. 'auto' becomes an explicit, shuffled engine list."""
        requested = _names(self.backend)
        skipped = self.exclude_backends | (cooling or set())
        if not skipped:
            return self.backend
        pool = [k for k in enabled if k not in DISABLED_BACKENDS] if requested & {"auto", "all"} else list(requested)
        candidates = [k for k in pool if k not in self.exclude_backends]
        if not candidates:
            raise DDGSConfigurationError("Every configured DDGS backend is excluded by DDGS_EXCLUDE_BACKENDS.")
        keys = [k for k in candidates if k not in skipped]
        if not keys:
            raise AllEnginesCoolingDown(sorted(candidates))
        random.shuffle(keys)
        return ",".join(keys)

    def web_engines_available(self, enabled: list[str]) -> bool:
        """False when every configured web engine is excluded or cooling down."""
        cooling = set(self.cooldown.suspended())
        requested = _names(self.backend)
        pool = enabled if requested & {"auto", "all"} else list(requested)
        return any(k not in self.exclude_backends and k not in cooling and k not in KNOWLEDGE_ENGINES
                   and k not in DISABLED_BACKENDS for k in pool)

    @staticmethod
    def _record_statuses(client: Any, engines: dict[str, Any], diagnostics: list) -> None:
        """Wrap each engine's HTTP client to keep its status codes (DDGS 9.16.1 internals)."""
        for key, engine_class in engines.items():
            build = yahoo_both_layouts_class() if key == "yahoo" else engine_class
            instance = build(proxy=client._proxy, timeout=client._timeout, verify=client._verify)
            original = instance.http_client.request

            def recording_request(*args: Any, _original=original, _key=key, **kwargs: Any):
                try:
                    response = _original(*args, **kwargs)
                except Exception as exc:
                    diagnostics.append({"engine": _key, "status": None, "error": type(exc).__name__})
                    raise
                status: Any = response.status_code
                if _key == "yahoo" and status == 200 and YAHOO_TEMPORARY_ERROR in (response.text or ""):
                    status = "temporary_error"
                diagnostics.append({"engine": _key, "status": status})
                return response

            instance.http_client.request = recording_request
            client._engines_cache[engine_class] = instance

    def _sync_search(self, query: str, limit: int) -> list[dict[str, Any]]:
        from ddgs import DDGS
        from ddgs.engines import ENGINES
        backend = self.resolve_backend(list(ENGINES["text"]), set(self.cooldown.suspended()))
        client = DDGS(timeout=self.http_timeout_seconds)
        diagnostics = getattr(_diagnostics, "value", None)
        if diagnostics is not None:
            self._record_statuses(client, ENGINES["text"], diagnostics)
        return client.text(query, region=self.region, max_results=limit, backend=backend)

    def _run_recorded(self, query: str, limit: int, diagnostics: list) -> list[dict[str, Any]]:
        # Thread-local, so concurrent searches never share a diagnostics list.
        _diagnostics.value = diagnostics
        try:
            return self._sync_search(query, limit)
        finally:
            _diagnostics.value = None

    @staticmethod
    def summarize_engines(diagnostics: list[dict[str, Any]]) -> dict[str, list]:
        per_engine: dict[str, list] = {}
        for item in diagnostics:
            per_engine.setdefault(item["engine"], []).append(
                item["status"] if item["status"] is not None else item.get("error"))
        return per_engine

    @staticmethod
    def all_engines_blocked(per_engine: dict[str, list]) -> bool:
        """True when no contacted web engine gave a normal 200 response."""
        web = {e: s for e, s in per_engine.items() if e not in KNOWLEDGE_ENGINES}
        return bool(web) and all(200 not in statuses for statuses in web.values())

    async def search(self, query: str, limit: int, language: str | None = None,
                     resource_type: ResourceType = ResourceType.any) -> ProviderSearchOutcome:
        started = time.perf_counter()
        warnings: list[str] = []
        diagnostics: list[dict[str, Any]] = []
        if language:
            warnings.append(f"DDGS searches region '{self.region}'; language '{language}' "
                            "is only applied afterwards where it is detectable.")
        fetch_limit = limit
        if resource_type != ResourceType.any:
            fetch_limit = min(MAX_CANDIDATES, max(limit, limit * TYPED_CANDIDATE_MULTIPLIER))
            warnings.append(f"DDGS text search cannot enforce resource_type={resource_type.value}; "
                            f"{fetch_limit} candidates were fetched and filtered after retrieval.")

        def outcome(results=(), error=None, raw=None):
            elapsed = (time.perf_counter() - started) * 1000
            if error:
                error = ProviderError(provider=self.name, code=error[0], message=error[1],
                                      retryable=error[2], elapsed_ms=round(elapsed, 3))
            per_engine = self.summarize_engines(diagnostics)
            return ProviderSearchOutcome(provider=self.name, actual_query=query, results=list(results),
                                         elapsed_ms=round(elapsed, 3), warnings=warnings, error=error,
                                         configured_deadline_seconds=self.overall_deadline_seconds,
                                         raw_response={"results": raw, "engine_http_statuses": per_engine,
                                                       "engines_cooling_down": self.cooldown.suspended()})

        try:
            validate_backend(self.backend, self.exclude_backends)
        except ImportError as exc:
            return outcome(error=("unavailable", f"ddgs is not installed: {exc}", False))
        except DDGSConfigurationError as exc:
            return outcome(error=("configuration_error", str(exc), False))

        cooling = self.cooldown.suspended()
        if cooling:
            warnings.append(f"Skipped DDGS engines that are cooling down: {sorted(cooling)}")
            if not self.web_engines_available(list(enabled_text_backends())):
                # Send nothing upstream while every engine is paused; say why.
                return outcome(error=("rate_limited", "Every DDGS web engine is cooling down after "
                                                      f"blocking us: {sorted(cooling)}", True))
        try:
            rows = await asyncio.wait_for(
                asyncio.to_thread(self._run_recorded, query, fetch_limit, diagnostics),
                timeout=self.overall_deadline_seconds)
        except DDGSConfigurationError as exc:
            return outcome(error=("configuration_error", str(exc), False))
        except AllEnginesCoolingDown as exc:
            return outcome(error=("rate_limited", f"Every DDGS engine is cooling down: {exc}", True))
        except TimeoutError as exc:
            self.cooldown.update(self.summarize_engines(diagnostics))
            if time.perf_counter() - started < self.overall_deadline_seconds:
                return outcome(error=("timeout", f"DDGS HTTP request timed out: {exc}"[:500], True))
            warnings.append("The overall deadline elapsed; the DDGS worker thread may still be "
                            "running in the background and its result will be discarded.")
            return outcome(error=("timeout", f"DDGS exceeded the {self.overall_deadline_seconds}s "
                                             "overall deadline.", True))
        except Exception as exc:  # DDGS raises engine-specific exception types.
            per_engine = self.summarize_engines(diagnostics)
            self.cooldown.update(per_engine)
            if self.all_engines_blocked(per_engine):
                # No web engine answered with 200: "no results" here means we were refused.
                statuses = {s for values in per_engine.values() for s in values}
                code = "rate_limited" if statuses & BLOCKING_STATUSES else "upstream_error"
                return outcome(error=(code, f"No upstream engine answered normally: {per_engine}", True))
            if "no results found" in str(exc).casefold():
                return outcome(raw=[])
            code, retryable = _classify(exc)
            return outcome(error=(code, f"DDGS search failed: {type(exc).__name__}: {exc}"[:500], retryable))
        per_engine = self.summarize_engines(diagnostics)
        self.cooldown.update(per_engine)
        if not isinstance(rows, list):
            return outcome(error=("invalid_response",
                                  f"Invalid DDGS response: expected a list, got {type(rows).__name__}", False))
        blocked = {e: s for e, s in per_engine.items() if 200 not in s}
        if blocked:
            warnings.append(f"Upstream engines that did not answer normally: {blocked}")
        results, skipped = self._normalize(rows, resource_type)
        if skipped:
            warnings.append(f"Skipped {skipped} DDGS row(s) without a usable title/link.")
        return outcome(results[:limit], raw=rows)

    def _normalize(self, rows: list[Any], requested: ResourceType) -> tuple[list[SearchResult], int]:
        results, skipped = [], 0
        for row in rows:
            title = row.get("title") if isinstance(row, dict) else None
            url = row.get("href") if isinstance(row, dict) else None
            if not isinstance(title, str) or not title.strip() or not isinstance(url, str) or not is_usable_url(url):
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
    """Sync DDGS tool with the WebResourceSearch interface."""

    def __init__(self, provider: SearchProvider | None = None):
        self.provider = provider or DDGSProvider.from_settings()

    def search(self, query: str, max_results: int = 5, **_: Any) -> WebSearchResponse:
        result = run_sync(self.provider.search(query, max_results))
        rows = [{"title": r.title, "url": r.url, "content": r.snippet, "score": None,
                 "source": r.provider} for r in result.results]
        error = f"ddgs_{result.error.code}" if result.error else None
        return WebSearchResponse(query, rows, result.elapsed_ms / 1000, error)
