"""Clean wrapper around the Tavily search API.

The agent interacts only with `TavilySearchTool.search(...)` and receives a
normalized list of candidates. Tavily's raw payload shape stays contained here.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import requests

from ..utils.url_utils import dedupe_by_url, domain_of

TAVILY_ENDPOINT = "https://api.tavily.com/search"


class TavilyError(RuntimeError):
    """Raised for missing key, auth, rate-limit, or transport errors."""


@dataclass
class TavilyResult:
    title: str
    url: str
    content: str
    score: float
    source: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "url": self.url,
            "content": self.content,
            "score": self.score,
            "source": self.source,
        }


@dataclass
class TavilySearchResponse:
    query: str
    results: list[TavilyResult] = field(default_factory=list)
    latency_s: float = 0.0
    error: str | None = None

    def as_dicts(self) -> list[dict[str, Any]]:
        return [r.as_dict() for r in self.results]


class TavilySearchTool:
    def __init__(
        self,
        api_key: str | None,
        max_results: int = 5,
        search_depth: str = "basic",
        timeout: int = 30,
        include_domains: list[str] | None = None,
        exclude_domains: list[str] | None = None,
    ):
        self.api_key = api_key
        self.max_results = max_results
        self.search_depth = search_depth
        self.timeout = timeout
        self.include_domains = include_domains or []
        self.exclude_domains = exclude_domains or []
        self._session = requests.Session()

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def search(
        self,
        query: str,
        max_results: int | None = None,
        include_domains: list[str] | None = None,
    ) -> TavilySearchResponse:
        """Search Tavily and return normalized, deduplicated candidates.

        Pass include_domains to restrict one call (e.g. YouTube-only) without
        changing the tool's default include/exclude lists.
        """
        if not self.is_configured:
            return TavilySearchResponse(
                query=query,
                error="TAVILY_API_KEY is not set. Add it to your .env file.",
            )

        n = max_results or self.max_results
        payload: dict[str, Any] = {
            "api_key": self.api_key,
            "query": query,
            "max_results": max(1, min(int(n), 10)),
            "search_depth": self.search_depth,
        }
        domains = include_domains if include_domains is not None else self.include_domains
        if domains:
            payload["include_domains"] = domains
        if self.exclude_domains:
            payload["exclude_domains"] = self.exclude_domains

        start = time.perf_counter()
        try:
            r = self._session.post(TAVILY_ENDPOINT, json=payload, timeout=self.timeout)
        except requests.Timeout:
            return TavilySearchResponse(query=query, latency_s=time.perf_counter() - start,
                                        error=f"Tavily timed out after {self.timeout}s")
        except requests.RequestException as exc:
            return TavilySearchResponse(query=query, latency_s=time.perf_counter() - start,
                                        error=f"Tavily request failed: {exc}")

        latency = time.perf_counter() - start

        if r.status_code == 401:
            return TavilySearchResponse(query=query, latency_s=latency,
                                        error="Tavily auth failed (401). Check TAVILY_API_KEY.")
        if r.status_code == 429:
            return TavilySearchResponse(query=query, latency_s=latency,
                                        error="Tavily rate limit reached (429). Try again later.")
        if r.status_code >= 400:
            return TavilySearchResponse(query=query, latency_s=latency,
                                        error=f"Tavily error {r.status_code}: {r.text[:200]}")

        try:
            data = r.json()
        except ValueError:
            return TavilySearchResponse(query=query, latency_s=latency,
                                        error="Tavily returned non-JSON response")

        return self._parse(query, data, latency)

    @staticmethod
    def _parse(query: str, data: dict, latency: float) -> TavilySearchResponse:
        raw_results = data.get("results") or []
        deduped = dedupe_by_url(raw_results, url_key="url")
        parsed: list[TavilyResult] = []
        for item in deduped:
            url = str(item.get("url", "")).strip()
            if not url:
                continue
            parsed.append(
                TavilyResult(
                    title=str(item.get("title", "")).strip(),
                    url=url,
                    content=str(item.get("content", "") or item.get("snippet", "")).strip(),
                    score=float(item.get("score", 0.0) or 0.0),
                    source=domain_of(url),
                )
            )
        return TavilySearchResponse(query=query, results=parsed, latency_s=latency)
