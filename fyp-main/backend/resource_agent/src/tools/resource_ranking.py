"""Transparent lexical ranking, URL dedupe and heuristic classification.

Scores are query-term overlap ratios, not semantic relevance. Roman Urdu and
Urdu script are matched lexically plus the editable alias map in
config/domain_aliases.json; nothing is translated.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from ..models.resource_search import ResourceType, SearchResult, Source
from .local_resources import ALIASES as PLURAL_FOLDS, canonical_url

TOKEN_RE = re.compile(r"[a-z0-9]+|[\u0600-\u06ff]+")
URDU_RE = re.compile(r"[\u0600-\u06ff]")
TITLE_WEIGHT, BODY_WEIGHT = 0.7, 0.3

# Function words only; they would otherwise dilute overlap ratios.
STOPWORDS = frozenset("""
a an the to of on in for with and or is are be been was were that this it its as by from at into
how what why when where which who do does did can could should would will i me my we you your
please want need like show tell explain about using use get give find
automotive automobile vehicle car cars
ki ka ke ko hai hain ho hota hoti hote se mein main par per aur ya kya kaise kyun kab kahan
karun karen karo karna karne karta karti karte kar jata jati jate raha rahi rahe
mujhe mera meri hum ap aap yeh ye woh wo is us gari gaari gadi nahi nahin bhi
""".split())


def tokens(text: str) -> list[str]:
    words = TOKEN_RE.findall((text or "").casefold())
    return [PLURAL_FOLDS.get(w, w) for w in words
            if w not in STOPWORDS and (len(w) > 1 or w.isdigit())]


@dataclass(frozen=True)
class AliasGroup:
    canonical: str
    variants: tuple[tuple[str, ...], ...]


def load_alias_groups(path: Path | None) -> list[AliasGroup]:
    if not path or not Path(path).exists():
        return []
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    groups = []
    for canonical, values in data.items():
        if not isinstance(values, list):
            continue
        phrases = [str(canonical), *(str(v) for v in values)]
        variants = tuple(dict.fromkeys(tuple(tokens(p)) for p in phrases if tokens(p)))
        if variants:
            groups.append(AliasGroup(str(canonical), variants))
    return groups


def _find_free(sequence: list[str], consumed: list[bool], phrase: tuple[str, ...]) -> int:
    n = len(phrase)
    return next((i for i in range(len(sequence) - n + 1)
                 if tuple(sequence[i:i + n]) == phrase and not any(consumed[i:i + n])), -1)


@dataclass(frozen=True)
class QueryConcepts:
    """Each concept is satisfied if any one of its variants appears in a field."""
    concepts: tuple[tuple[tuple[str, ...], ...], ...]
    matched_aliases: tuple[str, ...]

    def __len__(self) -> int:
        return len(self.concepts)


def query_concepts(query: str, groups: list[AliasGroup]) -> QueryConcepts:
    sequence = tokens(query)
    consumed = [False] * len(sequence)
    concepts, matched = [], []
    for group in groups:
        hit = False
        for variant in sorted(group.variants, key=len, reverse=True):
            while (start := _find_free(sequence, consumed, variant)) >= 0:
                consumed[start:start + len(variant)] = [True] * len(variant)
                hit = True
        if hit:
            concepts.append(group.variants)
            matched.append(group.canonical)
    for token, used in zip(sequence, consumed):
        if not used and ((token,),) not in concepts:
            concepts.append(((token,),))
    return QueryConcepts(tuple(concepts), tuple(matched))


def lexical_score(concepts: QueryConcepts, title: str, body: str) -> float:
    if not len(concepts):
        return 0.0
    title_terms, body_terms = set(tokens(title)), set(tokens(body))

    def hits(terms: set[str]) -> int:
        return sum(any(all(t in terms for t in variant) for variant in concept)
                   for concept in concepts.concepts)

    score = (TITLE_WEIGHT * hits(title_terms) + BODY_WEIGHT * hits(body_terms)) / len(concepts)
    return round(min(1.0, score), 4)


def expand_for_local_index(query: str, concepts: QueryConcepts) -> str:
    """Append canonical English alias names so the English transcript index can match."""
    return " ".join(dict.fromkeys([query, *concepts.matched_aliases]))


def dedupe_key(url: str) -> str:
    return canonical_url(url) or (url or "").strip()


def deduplicate(results: list[SearchResult]) -> tuple[list[SearchResult], int]:
    """Keep the first occurrence; callers put local results first so they win."""
    seen, unique = set(), []
    for result in results:
        key = dedupe_key(result.url)
        if key in seen:
            continue
        seen.add(key)
        unique.append(result)
    return unique, len(results) - len(unique)


def rank_results(concepts: QueryConcepts, results: list[tuple[int, SearchResult]]) -> list[SearchResult]:
    """Sort by lexical score, then provider result position, then local before web.

    `results` pairs each result with its position in its own provider's list.
    """
    for _, result in results:
        result.relevance_score = lexical_score(concepts, result.title, result.snippet)
    ordered = sorted(results, key=lambda pair: (-(pair[1].relevance_score or 0), pair[0],
                                                0 if pair[1].source == Source.local else 1))
    return [result for _, result in ordered]


def infer_type(url: str, title: str = "") -> tuple[ResourceType, str]:
    lowered = (url or "").casefold()
    host = (urlsplit(lowered).hostname or "").removeprefix("www.").removeprefix("m.")
    if host in ("youtube.com", "youtu.be") or host.endswith(".youtube.com"):
        return ResourceType.video, "heuristic:url_domain"
    if urlsplit(lowered).path.endswith(".pdf"):
        return ResourceType.pdf, "heuristic:url_extension"
    if re.search(r"\b(?:e?book|manual|handbook)\b", title or "", re.IGNORECASE):
        return ResourceType.book, "heuristic:title_keyword"
    if lowered.startswith(("http://", "https://")):
        return ResourceType.webpage, "heuristic:http_url"
    return ResourceType.unknown, "heuristic:insufficient_metadata"


def infer_language(text: str) -> tuple[str, str]:
    if URDU_RE.search(text or ""):
        return "ur", "heuristic:urdu_script"
    return "unknown", "heuristic:insufficient_metadata"
