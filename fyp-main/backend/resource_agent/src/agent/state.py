"""Explicit, inspectable agent state.

Holds everything the controller tracks across steps and knows how to render a
compact view for the model (so we never dump full page bodies repeatedly).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from ..utils.url_utils import normalize_url


@dataclass
class Candidate:
    """A resource the agent has seen via search, and optionally fetched."""
    title: str
    url: str
    snippet: str
    source: str
    tavily_score: float = 0.0
    found_via_query: str = ""
    fetched: bool = False
    fetched_text: str = ""
    fetch_error: str | None = None
    view_count: int | None = None  # YouTube views, when known

    @property
    def norm_url(self) -> str:
        return normalize_url(self.url)


@dataclass
class StepRecord:
    step: int
    llm_latency_s: float = 0.0
    action: str = ""
    arguments: dict[str, Any] = field(default_factory=dict)
    tool_latency_s: float = 0.0
    note: str = ""
    parse_error: str | None = None
    raw_output: str = ""


@dataclass
class AgentState:
    student_query: str
    skill_level: str = "beginner"  # beginner | intermediate | advanced
    candidates: list[Candidate] = field(default_factory=list)
    search_queries: list[str] = field(default_factory=list)
    fetched_urls: list[str] = field(default_factory=list)
    steps: list[StepRecord] = field(default_factory=list)

    # counters (budgets enforced by the controller)
    search_calls: int = 0
    fetch_calls: int = 0
    step_count: int = 0

    # timings / metrics
    llm_calls: int = 0
    llm_latency_s: float = 0.0
    tavily_latency_s: float = 0.0
    fetch_latency_s: float = 0.0

    def find_candidate(self, url: str) -> Candidate | None:
        target = normalize_url(url)
        for c in self.candidates:
            if c.norm_url == target:
                return c
        return None

    def add_candidates(self, results, query: str) -> int:
        """Add new candidates from a search, skipping URL duplicates. Returns count added."""
        added = 0
        existing = {c.norm_url for c in self.candidates}
        for r in results:
            norm = normalize_url(r.url)
            if not norm or norm in existing:
                continue
            existing.add(norm)
            self.candidates.append(
                Candidate(
                    title=r.title,
                    url=r.url,
                    snippet=r.content,
                    source=r.source,
                    tavily_score=r.score,
                    found_via_query=query,
                )
            )
            added += 1
        return added

    # -- model-facing rendering -------------------------------------------

    def budget_view(self, max_search: int, max_fetch: int, max_steps: int) -> dict[str, int]:
        return {
            "searches_used": self.search_calls,
            "searches_remaining": max(0, max_search - self.search_calls),
            "fetches_used": self.fetch_calls,
            "fetches_remaining": max(0, max_fetch - self.fetch_calls),
            "steps_used": self.step_count,
            "steps_remaining": max(0, max_steps - self.step_count),
        }

    def candidates_view(self, snippet_chars: int = 150, max_items: int = 12) -> list[dict[str, Any]]:
        """Compact list the model can reference by URL when fetching / finalizing.

        Bounded in both item count and per-item text so the prompt stays small
        on every turn (full fetched text is delivered via the turn observation).
        """
        view = []
        for i, c in enumerate(self.candidates[:max_items], start=1):
            entry = {
                "index": i,
                "title": c.title,
                "url": c.url,
                "source": c.source,
                "snippet": (c.snippet or "")[:snippet_chars],
                "fetched": c.fetched,
            }
            if c.fetched and c.fetched_text:
                # Short reminder only; the full extract was shown right after fetching.
                entry["fetched_excerpt"] = c.fetched_text[:snippet_chars]
            if c.fetch_error:
                entry["fetch_error"] = c.fetch_error
            if c.view_count is not None:
                entry["youtube_views"] = c.view_count
            view.append(entry)
        return view

    def render_state_message(self, max_search: int, max_fetch: int, max_steps: int) -> str:
        payload = {
            "student_query": self.student_query,
            "skill_level": self.skill_level,
            "budget": self.budget_view(max_search, max_fetch, max_steps),
            "search_queries_so_far": self.search_queries,
            "candidates_seen": self.candidates_view(),
        }
        # Compact (no indent) to minimize tokens processed each turn.
        return json.dumps(payload, ensure_ascii=False)

    def metrics(self) -> dict[str, Any]:
        return {
            "llm_calls": self.llm_calls,
            "search_calls": self.search_calls,
            "fetch_calls": self.fetch_calls,
            "agent_steps": self.step_count,
            "candidates_retrieved": len(self.candidates),
            "llm_latency_s": round(self.llm_latency_s, 3),
            "tavily_latency_s": round(self.tavily_latency_s, 3),
            "fetch_latency_s": round(self.fetch_latency_s, 3),
        }
