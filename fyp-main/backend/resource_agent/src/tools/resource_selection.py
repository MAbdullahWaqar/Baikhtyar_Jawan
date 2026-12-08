"""⑧ Select: one video + one article + one PDF when available, suited to the learner's level.

Level is a small, visible score adjustment from title/URL markers (stored in
`score_components["level_adjustment"]`), not a hard filter: a slightly
advanced page on exactly the right topic still beats a basic page on the
wrong one.

A type is only forced in when its best result scores at least
MIN_SLOT_FRACTION of the top result, so a weak PDF never displaces a strong
video just to fill the slot. Remaining places are filled by score.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..agent.resource_agent import _ADVANCED_MARKERS, _BASIC_MARKERS, normalize_skill_level
from ..models.resource_search import ResourceType, SearchResult

LEVEL_STEP = 0.08
MIN_SLOT_FRACTION = 0.5
CATEGORIES = ("video", "article", "pdf")

BEGINNER_FRIENDLY = _BASIC_MARKERS + (
    "what is", "how does", "how do", "how it works", "how they work", "explained", "introduction",
    "overview", "guide", "fundamentals", "principle", "working of",
)
# Research papers and design documents are hard going for a trainee.
RESEARCH_MARKERS = _ADVANCED_MARKERS + (
    "journal", "proceedings", "thesis", "dissertation", "ieee", "ijert", "ijrte", "irjet", "ijcrt",
    "ijera", "modeling", "modelling", "optimization", "optimisation", "algorithm", "simulation",
    "design and development", "a review", "novel ",
)
HANDS_ON_MARKERS = (
    "diagnos", "troubleshoot", "testing", "test ", "wiring diagram", "oscilloscope", "waveform",
    "service manual", "repair", "specifications", "fault code", "dtc",
)


def category(result: SearchResult) -> str:
    if result.resource_type == ResourceType.video:
        return "video"
    if result.resource_type == ResourceType.pdf:
        return "pdf"
    return "article"


def _has(text: str, markers: tuple[str, ...]) -> bool:
    return any(m in text for m in markers)


def level_adjustment(result: SearchResult, level: str | None) -> float:
    if not level:
        return 0.0
    text = re.sub(r"[-_/+]+", " ", f"{result.url} {result.title}".casefold())
    level = normalize_skill_level(level)
    if level == "beginner":
        return (LEVEL_STEP if _has(text, BEGINNER_FRIENDLY) else 0.0) - (
            LEVEL_STEP if _has(text, RESEARCH_MARKERS) else 0.0)
    if level == "advanced":
        return (LEVEL_STEP if _has(text, HANDS_ON_MARKERS) else 0.0) - (
            LEVEL_STEP if _has(text, _BASIC_MARKERS) else 0.0)
    return -LEVEL_STEP / 2 if _has(text, RESEARCH_MARKERS) else 0.0


@dataclass
class Selection:
    chosen: list[SearchResult]
    # Next-best results per category, used to replace links that fail ⑨.
    backups: dict[str, list[SearchResult]] = field(default_factory=dict)
    missing: list[str] = field(default_factory=list)


def apply_level(ranked: list[SearchResult], level: str | None) -> list[SearchResult]:
    if not level:
        return ranked
    for r in ranked:
        adj = level_adjustment(r, level)
        if r.score_components is not None:
            r.score_components["level_adjustment"] = adj
        r.relevance_score = round(min(1.0, max(0.0, (r.relevance_score or 0.0) + adj)), 4)
    order = {id(r): i for i, r in enumerate(ranked)}
    return sorted(ranked, key=lambda r: (-(r.relevance_score or 0.0), order[id(r)]))


def select(ranked: list[SearchResult], limit: int, diverse: bool) -> Selection:
    if not diverse:
        return Selection(ranked[:limit], {"any": ranked[limit:]})
    by_cat = {c: [r for r in ranked if category(r) == c] for c in CATEGORIES}
    top = (ranked[0].relevance_score or 0.0) if ranked else 0.0
    chosen, missing = [], []
    for c in CATEGORIES:
        best = by_cat[c][0] if by_cat[c] else None
        if best is not None and (best.relevance_score or 0.0) >= MIN_SLOT_FRACTION * top:
            chosen.append(best)
        else:
            missing.append(c)
    chosen = chosen[:limit]
    for r in ranked:
        if len(chosen) >= limit:
            break
        if all(r is not c for c in chosen):
            chosen.append(r)
    position = {id(r): i for i, r in enumerate(ranked)}
    chosen.sort(key=lambda r: position[id(r)])
    taken = {id(r) for r in chosen}
    backups = {c: [r for r in by_cat[c] if id(r) not in taken] for c in CATEGORIES}
    return Selection(chosen, backups, missing)
