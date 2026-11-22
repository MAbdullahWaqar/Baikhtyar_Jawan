"""Environment settings for local-first curriculum + DDGS search.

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


@dataclass(frozen=True)
class ResourceSearchSettings:
    ddgs_backend: str = "auto"
    ddgs_region: str = "us-en"
    ddgs_http_timeout_seconds: int = 8
    ddgs_overall_deadline_seconds: float = 15.0
    local_min_relevance: float = 0.25
    local_min_match_count: int = 3
    alias_file: Path = ROOT / "config/domain_aliases.json"

    def __post_init__(self):
        if not 0 <= self.local_min_relevance <= 1:
            raise ValueError("LOCAL_MIN_RELEVANCE must be in [0, 1]")
        if self.local_min_match_count < 1:
            raise ValueError("LOCAL_MIN_MATCH_COUNT must be >= 1")
        if self.ddgs_http_timeout_seconds < 1 or self.ddgs_overall_deadline_seconds <= 0:
            raise ValueError("DDGS timeouts must be positive")


def load_resource_search_settings() -> ResourceSearchSettings:
    return ResourceSearchSettings(
        ddgs_backend=(os.getenv("DDGS_BACKEND") or "auto").strip(),
        ddgs_region=(os.getenv("DDGS_REGION") or "us-en").strip(),
        ddgs_http_timeout_seconds=_int("DDGS_HTTP_TIMEOUT_SECONDS", 8),
        ddgs_overall_deadline_seconds=_float("DDGS_OVERALL_DEADLINE_SECONDS", 15),
        local_min_relevance=_float("LOCAL_MIN_RELEVANCE", 0.25),
        local_min_match_count=_int("LOCAL_MIN_MATCH_COUNT", 3),
        alias_file=Path(os.getenv("DOMAIN_ALIAS_FILE") or ROOT / "config/domain_aliases.json"),
    )
