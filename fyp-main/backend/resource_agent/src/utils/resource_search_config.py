"""Environment settings for local-first curriculum + web resource search.

Read at call time (not import time) so values loaded from backend/.env by the
bridge are honoured.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .recommendation_config import ROOT


def _float(name: str, default: float) -> float:
    return float(os.getenv(name) or default)


def _int(name: str, default: int) -> int:
    return int(os.getenv(name) or default)


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return value.strip().casefold() in ("1", "true", "yes", "on")


def _str(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


@dataclass(frozen=True)
class ResourceSearchSettings:
    # DDGS: free fallback (scrapes search engines).
    ddgs_backend: str = "auto"
    ddgs_region: str = "us-en"
    ddgs_http_timeout_seconds: int = 8
    ddgs_overall_deadline_seconds: float = 15.0
    ddgs_exclude_backends: str = ""
    ddgs_cooldown_seconds: float = 60.0
    ddgs_challenge_cooldown_seconds: float = 600.0
    # Local curriculum catalogue.
    local_min_relevance: float = 0.25
    local_min_match_count: int = 3
    alias_file: Path = ROOT / "config/domain_aliases.json"
    # Reviewed catalogue (1 video + 1 article + 1 PDF per concept). None = not used,
    # so older tests keep searching only the transcript index; the loader sets it.
    catalogue_path: Path | None = None
    # Web retrieval order: official APIs first, free scrapers as fallback.
    youtube_api_key: str = ""
    youtube_min_views: int = 5000
    tavily_api_key: str = ""
    wikipedia_enabled: bool = True
    wikipedia_user_agent: str = "FYPResourceAgent/1.0 (educational auto-electrician tutor)"
    searxng_base_url: str = ""
    api_timeout_seconds: float = 10.0
    # Web result cache. Off unless switched on, so tests never share a cache.
    web_cache_enabled: bool = False
    web_cache_path: Path = ROOT / "runtime/web_cache.sqlite3"
    web_cache_ttl_hours: float = 72.0
    # ⑦ Ranking: S(d) = α·SEM + β·BM25F + γ·RRF. SEM is off unless switched on,
    # so tests never load the embedding model.
    rank_alpha: float = 0.5
    rank_beta: float = 0.3
    rank_gamma: float = 0.2
    semantic_enabled: bool = False
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_cache_dir: str = ""
    # ⑧ Selection: one video + one article + one PDF when available. Off unless
    # switched on (the loader does), so older tests keep their single-type behaviour.
    diversity_enabled: bool = False
    # ⑨ Final link check. Off unless switched on, so tests never use the network.
    verify_links: bool = False
    verify_timeout_seconds: float = 6.0

    def __post_init__(self):
        if not 0 <= self.local_min_relevance <= 1:
            raise ValueError("LOCAL_MIN_RELEVANCE must be in [0, 1]")
        if self.local_min_match_count < 1:
            raise ValueError("LOCAL_MIN_MATCH_COUNT must be >= 1")
        if self.ddgs_http_timeout_seconds < 1 or self.ddgs_overall_deadline_seconds <= 0:
            raise ValueError("DDGS timeouts must be positive")
        if self.ddgs_cooldown_seconds < 0 or self.ddgs_challenge_cooldown_seconds < 0:
            raise ValueError("DDGS cooldowns must be >= 0")
        if self.api_timeout_seconds <= 0 or self.web_cache_ttl_hours <= 0:
            raise ValueError("API timeout and cache TTL must be positive")
        weights = (self.rank_alpha, self.rank_beta, self.rank_gamma)
        if any(w < 0 for w in weights) or sum(weights) <= 0:
            raise ValueError("RANK_ALPHA/BETA/GAMMA must be >= 0 with a positive sum")
        if self.verify_timeout_seconds <= 0:
            raise ValueError("VERIFY_TIMEOUT_SECONDS must be positive")


def load_resource_search_settings() -> ResourceSearchSettings:
    return ResourceSearchSettings(
        ddgs_backend=_str("DDGS_BACKEND", "auto"),
        ddgs_region=_str("DDGS_REGION", "us-en"),
        ddgs_http_timeout_seconds=_int("DDGS_HTTP_TIMEOUT_SECONDS", 8),
        ddgs_overall_deadline_seconds=_float("DDGS_OVERALL_DEADLINE_SECONDS", 15),
        # Startpage answers automated traffic with challenge pages.
        ddgs_exclude_backends=_str("DDGS_EXCLUDE_BACKENDS", "startpage"),
        ddgs_cooldown_seconds=_float("DDGS_COOLDOWN_SECONDS", 60),
        ddgs_challenge_cooldown_seconds=_float("DDGS_CHALLENGE_COOLDOWN_SECONDS", 600),
        local_min_relevance=_float("LOCAL_MIN_RELEVANCE", 0.25),
        local_min_match_count=_int("LOCAL_MIN_MATCH_COUNT", 3),
        alias_file=Path(os.getenv("DOMAIN_ALIAS_FILE") or ROOT / "config/domain_aliases.json"),
        catalogue_path=Path(os.getenv("RESOURCE_CATALOGUE_PATH") or ROOT / "config/resource_catalogue.json"),
        youtube_api_key=_str("YOUTUBE_API_KEY"),
        youtube_min_views=_int("YOUTUBE_MIN_VIEWS", 5000),
        tavily_api_key=_str("TAVILY_API_KEY"),
        wikipedia_enabled=_bool("WIKIPEDIA_ENABLED", True),
        wikipedia_user_agent=_str("WIKIPEDIA_USER_AGENT",
                                  "FYPResourceAgent/1.0 (educational auto-electrician tutor)"),
        searxng_base_url=_str("SEARXNG_BASE_URL"),
        api_timeout_seconds=_float("WEB_API_TIMEOUT_SECONDS", 10),
        web_cache_enabled=_bool("WEB_CACHE_ENABLED", True),
        web_cache_path=Path(os.getenv("WEB_CACHE_PATH") or ROOT / "runtime/web_cache.sqlite3"),
        web_cache_ttl_hours=_float("WEB_CACHE_TTL_HOURS", 72),
        rank_alpha=_float("RANK_ALPHA", 0.5),
        rank_beta=_float("RANK_BETA", 0.3),
        rank_gamma=_float("RANK_GAMMA", 0.2),
        semantic_enabled=_bool("RANK_SEMANTIC_ENABLED", True),
        embedding_model=_str("RANK_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
        # The memory agent's verified MiniLM copy, when present, is reused (no download).
        embedding_cache_dir=_str("BJ_MEMORY_EMBEDDING_CACHE"),
        diversity_enabled=_bool("RESOURCE_DIVERSITY_ENABLED", True),
        verify_links=_bool("VERIFY_LINKS", True),
        verify_timeout_seconds=_float("VERIFY_TIMEOUT_SECONDS", 6),
    )
