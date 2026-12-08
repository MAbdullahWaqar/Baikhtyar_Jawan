"""Web retrieval providers and the order they are tried in.

Tier 1, official APIs (run together):
  * YouTube Data API v3 for videos (needs YOUTUBE_API_KEY; ~100 searches/day free)
  * Wikipedia API for concept articles (no key)
  * Tavily for articles and PDFs (needs TAVILY_API_KEY; 1,000 credits/month free)
Tier 2, free fallbacks (only when tier 1 returned fewer than `limit` results):
  * DDGS (with engine cooldown), then SearXNG if SEARXNG_BASE_URL is set

A provider without its key is skipped with a warning, never treated as a failure.
API keys are sent only to their own service and never appear in errors or logs.
"""
from __future__ import annotations

import asyncio
import html
import time
from typing import Any

import requests

from ..models.resource_search import (ProviderError, ProviderSearchOutcome, ResourceType,
                                      SearchResult, Source)
from ..utils.resource_search_config import ResourceSearchSettings, load_resource_search_settings
from .ddgs_provider import DDGSProvider, SearchProvider, is_usable_url
from .resource_ranking import infer_language, infer_type
from .tavily_tool import TavilySearchTool

YOUTUBE_API = "https://www.googleapis.com/youtube/v3"
MAX_FETCH = 25


def _outcome(provider: str, query: str, started: float, results=(), error=None,
             warnings=None, deadline: float | None = None) -> ProviderSearchOutcome:
    elapsed = round((time.perf_counter() - started) * 1000, 3)
    if error:
        error = ProviderError(provider=provider, code=error[0], message=error[1][:500],
                              retryable=error[2], elapsed_ms=elapsed)
    return ProviderSearchOutcome(provider=provider, actual_query=query, results=list(results),
                                 elapsed_ms=elapsed, warnings=list(warnings or []), error=error,
                                 configured_deadline_seconds=deadline)


def _request_error(exc: requests.RequestException) -> tuple[str, str, bool]:
    # Only the exception type: request URLs can contain API keys.
    if isinstance(exc, requests.Timeout):
        return "timeout", f"Request timed out ({type(exc).__name__})", True
    if isinstance(exc, requests.ConnectionError):
        return "connection_error", f"Connection failed ({type(exc).__name__})", True
    return "upstream_error", f"Request failed ({type(exc).__name__})", True


def _web_result(provider: str, title: str, url: str, snippet: str, **extra: Any) -> SearchResult:
    rtype, type_basis = infer_type(url, title)
    language, language_basis = infer_language(f"{title} {snippet}")
    return SearchResult(title=title, url=url, snippet=snippet, provider=provider, resource_type=rtype,
                        language=language, source=Source.web,
                        classification_basis=f"{type_basis};{language_basis}", **extra)


class YouTubeProvider(SearchProvider):
    """YouTube Data API v3: search.list (100 quota units) + videos.list (1 unit) for view counts."""
    name = "youtube"

    def __init__(self, api_key: str, min_views: int = 5000, timeout: float = 10.0):
        self.api_key = api_key
        self.min_views = min_views
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def _get(self, endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
        response = requests.get(f"{YOUTUBE_API}/{endpoint}", params={**params, "key": self.api_key},
                                timeout=self.timeout)
        if response.status_code != 200:
            reason = ""
            try:
                reason = response.json()["error"]["errors"][0]["reason"]
            except (ValueError, KeyError, IndexError, TypeError):
                pass
            raise _YouTubeHTTPError(response.status_code, reason)
        return response.json()

    def _sync_search(self, query: str, limit: int, language: str | None) -> list[SearchResult]:
        found = self._get("search", {
            "part": "snippet", "q": query, "type": "video", "maxResults": min(max(limit * 2, 5), MAX_FETCH),
            "safeSearch": "strict", "videoEmbeddable": "true",
            "relevanceLanguage": "ur" if (language or "").startswith("ur") else "en"})
        items = [i for i in found.get("items", []) if i.get("id", {}).get("videoId")]
        if not items:
            return []
        ids = [i["id"]["videoId"] for i in items]
        stats = self._get("videos", {"part": "statistics,contentDetails", "id": ",".join(ids)})
        views = {v["id"]: v.get("statistics", {}).get("viewCount") for v in stats.get("items", [])}
        results = []
        for item in items:
            vid, snippet = item["id"]["videoId"], item.get("snippet", {})
            count = views.get(vid)
            count = int(count) if isinstance(count, str) and count.isdigit() else None
            if count is not None and count < self.min_views:
                continue  # low-view videos are mostly unreviewed uploads
            results.append(_web_result(
                self.name, html.unescape(snippet.get("title", "")).strip(),
                f"https://www.youtube.com/watch?v={vid}", html.unescape(snippet.get("description", "")),
                author_or_channel=snippet.get("channelTitle"), published_date=snippet.get("publishedAt"),
                provider_score=float(count) if count is not None else None,
                provider_score_kind="youtube_view_count" if count is not None else None))
        return results[:limit]

    async def search(self, query: str, limit: int, language: str | None = None,
                     resource_type: ResourceType = ResourceType.any) -> ProviderSearchOutcome:
        started = time.perf_counter()
        if not self.configured:
            return _outcome(self.name, query, started,
                            error=("unavailable", "YOUTUBE_API_KEY is not set.", False))
        try:
            results = await asyncio.to_thread(self._sync_search, query, limit, language)
        except _YouTubeHTTPError as exc:
            return _outcome(self.name, query, started, error=exc.classify())
        except requests.RequestException as exc:
            return _outcome(self.name, query, started, error=_request_error(exc))
        except (ValueError, KeyError, TypeError) as exc:
            return _outcome(self.name, query, started,
                            error=("invalid_response", f"Unexpected YouTube response ({type(exc).__name__})", False))
        return _outcome(self.name, query, started, results, deadline=self.timeout)


class _YouTubeHTTPError(Exception):
    def __init__(self, status: int, reason: str):
        super().__init__(f"HTTP {status} {reason}")
        self.status, self.reason = status, reason

    def classify(self) -> tuple[str, str, bool]:
        if self.reason in ("quotaExceeded", "rateLimitExceeded", "userRateLimitExceeded") or self.status == 429:
            return "rate_limited", f"YouTube quota or rate limit reached ({self.reason or self.status}).", True
        if self.status in (400, 401, 403):
            return "configuration_error", f"YouTube rejected the API key or request ({self.reason or self.status}).", False
        return "upstream_error", f"YouTube API error HTTP {self.status}.", True


class WikipediaProvider(SearchProvider):
    """Wikipedia search with a short plain-text summary per article (no key needed)."""
    name = "wikipedia"

    def __init__(self, user_agent: str, timeout: float = 10.0, enabled: bool = True):
        self.user_agent = user_agent
        self.timeout = timeout
        self.enabled = enabled

    @property
    def configured(self) -> bool:
        return self.enabled

    def _sync_search(self, query: str, limit: int, wiki_language: str) -> list[SearchResult]:
        response = requests.get(
            f"https://{wiki_language}.wikipedia.org/w/api.php", timeout=self.timeout,
            headers={"User-Agent": self.user_agent},
            params={"action": "query", "generator": "search", "gsrsearch": query, "gsrlimit": min(limit, 10),
                    "prop": "extracts|info", "exintro": 1, "explaintext": 1, "exsentences": 3,
                    "inprop": "url", "format": "json", "formatversion": 2})
        if response.status_code == 429:
            raise _StatusError("rate_limited", "Wikipedia rate limit (HTTP 429).", True)
        if response.status_code != 200:
            raise _StatusError("upstream_error", f"Wikipedia HTTP {response.status_code}.", True)
        pages = response.json().get("query", {}).get("pages", [])
        pages.sort(key=lambda page: page.get("index", 999))
        return [_web_result(self.name, page["title"], page["fullurl"], (page.get("extract") or "").strip(),
                            author_or_channel=f"{wiki_language}.wikipedia.org")
                for page in pages if page.get("fullurl") and page.get("title") and page.get("extract")]

    async def search(self, query: str, limit: int, language: str | None = None,
                     resource_type: ResourceType = ResourceType.any) -> ProviderSearchOutcome:
        started = time.perf_counter()
        # Urdu Wikipedia is small, so only Urdu-script queries search it.
        wiki_language = "ur" if language == "ur" else "en"
        try:
            results = await asyncio.to_thread(self._sync_search, query, limit, wiki_language)
        except _StatusError as exc:
            return _outcome(self.name, query, started, error=exc.args)
        except requests.RequestException as exc:
            return _outcome(self.name, query, started, error=_request_error(exc))
        except (ValueError, KeyError, TypeError) as exc:
            return _outcome(self.name, query, started,
                            error=("invalid_response", f"Unexpected Wikipedia response ({type(exc).__name__})", False))
        return _outcome(self.name, query, started, results, deadline=self.timeout)


class _StatusError(Exception):
    pass


class TavilyProvider(SearchProvider):
    """Tavily web search (articles and PDFs). Its generated answer is never requested."""
    name = "tavily"

    def __init__(self, api_key: str, timeout: float = 10.0, tool: TavilySearchTool | None = None):
        self.tool = tool or TavilySearchTool(api_key, max_results=10, search_depth="basic", timeout=int(timeout))
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return self.tool.is_configured

    async def search(self, query: str, limit: int, language: str | None = None,
                     resource_type: ResourceType = ResourceType.any) -> ProviderSearchOutcome:
        started = time.perf_counter()
        if not self.configured:
            return _outcome(self.name, query, started, error=("unavailable", "TAVILY_API_KEY is not set.", False))
        response = await asyncio.to_thread(self.tool.search, query, min(max(limit, 5), 10))
        if response.error:
            text = response.error.casefold()
            if "401" in text or "auth" in text:
                error = ("configuration_error", "Tavily rejected the API key (401).", False)
            elif "429" in text or "rate limit" in text:
                error = ("rate_limited", "Tavily rate limit or credits exhausted (429).", True)
            elif "timed out" in text:
                error = ("timeout", "Tavily timed out.", True)
            else:
                error = ("upstream_error", "Tavily request failed.", True)
            return _outcome(self.name, query, started, error=error)
        results = [_web_result(self.name, r.title, r.url, r.content, provider_score=r.score,
                               provider_score_kind="tavily_relevance")
                   for r in response.results if r.title and is_usable_url(r.url)]
        return _outcome(self.name, query, started, results[:max(limit, 5)], deadline=self.timeout)


class SearXNGProvider(SearchProvider):
    """Self-hosted SearXNG (optional). Blocked upstream engines are reported, not hidden as empty."""
    name = "searxng"

    def __init__(self, base_url: str, timeout: float = 12.0):
        self.base_url = (base_url or "").rstrip("/")
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.base_url)

    @staticmethod
    def blocked_code(unresponsive: list) -> str:
        text = " ".join(str(reason).casefold() for _, reason in unresponsive)
        if any(word in text for word in ("too many requests", "captcha", "access denied", "suspended")):
            return "rate_limited"
        return "timeout" if "timeout" in text else "upstream_error"

    def _sync_search(self, query: str, language: str | None) -> dict[str, Any]:
        lang = "ur" if language == "ur" else ("all" if language == "roman-ur" else "en")
        response = requests.get(f"{self.base_url}/search", timeout=self.timeout,
                                params={"q": query, "format": "json", "language": lang, "safesearch": 1})
        if response.status_code != 200:
            raise _StatusError("upstream_error", f"SearXNG HTTP {response.status_code}.", True)
        return response.json()

    async def search(self, query: str, limit: int, language: str | None = None,
                     resource_type: ResourceType = ResourceType.any) -> ProviderSearchOutcome:
        started = time.perf_counter()
        if not self.configured:
            return _outcome(self.name, query, started, error=("unavailable", "SEARXNG_BASE_URL is not set.", False))
        try:
            payload = await asyncio.to_thread(self._sync_search, query, language)
        except _StatusError as exc:
            return _outcome(self.name, query, started, error=exc.args)
        except requests.RequestException as exc:
            return _outcome(self.name, query, started, error=_request_error(exc))
        except ValueError:
            return _outcome(self.name, query, started, error=("invalid_response", "SearXNG returned non-JSON.", False))
        rows = payload.get("results") or []
        unresponsive = payload.get("unresponsive_engines") or []
        results = [_web_result(self.name, str(r.get("title", "")).strip(), r["url"], str(r.get("content") or ""),
                               provider_score=r.get("score"), provider_score_kind="searxng_native")
                   for r in rows if isinstance(r.get("url"), str) and is_usable_url(r["url"]) and r.get("title")]
        warnings = [f"SearXNG engines that did not answer: {unresponsive}"] if unresponsive else []
        if not results and unresponsive:
            return _outcome(self.name, query, started, warnings=warnings,
                            error=(self.blocked_code(unresponsive), f"SearXNG engines blocked: {unresponsive}", True))
        return _outcome(self.name, query, started, results[:limit], warnings=warnings, deadline=self.timeout)


class WebRetrieval(SearchProvider):
    """Official APIs first (together), then free fallbacks one by one until `limit` is reached."""
    name = "web"

    def __init__(self, primary: list[SearchProvider], fallback: list[SearchProvider]):
        self.primary = primary
        self.fallback = fallback

    @classmethod
    def from_settings(cls, settings: ResourceSearchSettings | None = None) -> "WebRetrieval":
        s = settings or load_resource_search_settings()
        timeout = s.api_timeout_seconds
        return cls(
            primary=[YouTubeProvider(s.youtube_api_key, s.youtube_min_views, timeout),
                     WikipediaProvider(s.wikipedia_user_agent, timeout, s.wikipedia_enabled),
                     TavilyProvider(s.tavily_api_key, timeout)],
            fallback=[DDGSProvider.from_settings(s), SearXNGProvider(s.searxng_base_url, timeout + 2)])

    @staticmethod
    def _suits(provider: SearchProvider, resource_type: ResourceType) -> bool:
        if isinstance(provider, YouTubeProvider):
            return resource_type in (ResourceType.any, ResourceType.video)
        if isinstance(provider, WikipediaProvider):
            return resource_type in (ResourceType.any, ResourceType.webpage)
        return True

    async def search(self, query: str, limit: int, language: str | None = None,
                     resource_type: ResourceType = ResourceType.any) -> ProviderSearchOutcome:
        started = time.perf_counter()
        warnings: list[str] = []
        children: list[ProviderSearchOutcome] = []

        def usable(providers):
            chosen = []
            for p in providers:
                if not getattr(p, "configured", True):
                    warnings.append(f"{p.name} skipped: not configured.")
                elif not self._suits(p, resource_type):
                    warnings.append(f"{p.name} skipped: does not provide resource_type={resource_type.value}.")
                else:
                    chosen.append(p)
            return chosen

        def keep(outcome):
            if resource_type != ResourceType.any:
                outcome.results = [r for r in outcome.results if r.resource_type == resource_type]
            children.append(outcome)
            warnings.extend(f"{outcome.provider}: {w}" for w in outcome.warnings)

        primary = usable(self.primary)
        for outcome in await asyncio.gather(*(p.search(query, limit, language, resource_type) for p in primary)):
            keep(outcome)
        # Interleave providers so one source cannot fill every slot before ranking.
        merged = _interleave([c.results for c in children])
        for provider in usable(self.fallback):
            if len(merged) >= limit:
                break
            outcome = await provider.search(query, limit, language, resource_type)
            keep(outcome)
            merged += outcome.results

        failures = [c.error for c in children if c.error]
        error = None
        if not merged and children and len(failures) == len(children):
            last = failures[-1]
            error = ProviderError(provider=self.name, code=last.code, retryable=last.retryable,
                                  message="Every web provider failed: " + "; ".join(
                                      f"{f.provider}={f.code}" for f in failures),
                                  elapsed_ms=round((time.perf_counter() - started) * 1000, 3))
        result = _outcome(self.name, query, started, merged, warnings=warnings)
        result.error = error
        result.children = children
        return result


def _interleave(lists: list[list[SearchResult]]) -> list[SearchResult]:
    out, index = [], 0
    while any(index < len(items) for items in lists):
        out.extend(items[index] for items in lists if index < len(items))
        index += 1
    return out
