"""Reviewed curriculum catalogue: one video, one article and one PDF per concept.

File: config/resource_catalogue.json (override with RESOURCE_CATALOGUE_PATH).
Each concept lists the curriculum topic labels it covers. A question is matched
to the single best concept by the same two signals as the main ranking:

  match = 0.5 · SEM + 0.5 · LEX
  SEM  MiniLM cosine between the question and "concept name. topic labels"
       (concept vectors are computed once and cached)
  LEX  IDF-weighted share of the question's words found in the concept name
       (weight 1.0) or its topic labels (0.8); words absent from the whole
       catalogue are ignored, so Roman Urdu filler neither helps nor blocks

Only the best concept is used, and only when match >= MIN_MATCH and it shares at
least one word with the question. Uncertain questions go to the web instead of
returning a wrong concept. Without the embedding model, LEX alone must reach
MIN_LEXICAL_ONLY.
"""
from __future__ import annotations

import json
import math
import threading
from dataclasses import dataclass
from pathlib import Path

from ..models.resource_search import ResourceType, SearchResult, Source
from .question_intent import basics_concept_id
from .resource_ranking import QueryConcepts, tokens

PROVIDER = "curriculum_catalogue"
SEM_WEIGHT, LEX_WEIGHT = 0.5, 0.5
MIN_MATCH = 0.45
MIN_LEXICAL_ONLY = 0.5
NAME_WEIGHT, TOPIC_WEIGHT = 1.0, 0.8
TOPICS_IN_EMBEDDING = 6


@dataclass(frozen=True)
class CatalogueConcept:
    id: str
    name: str
    topics: tuple[str, ...]
    items: tuple[tuple[ResourceType, str, str], ...]  # (type, url, title)


def load_catalogue(path: Path) -> list[CatalogueConcept]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    concepts = []
    for entry in data:
        items = []
        for key, rtype in (("video", ResourceType.video), ("article", ResourceType.webpage),
                           ("pdf", ResourceType.pdf)):
            slot = entry.get(key) or {}
            if slot.get("url"):
                items.append((rtype, slot["url"], (slot.get("title") or entry["name"]).strip()))
        if items:
            concepts.append(CatalogueConcept(entry["id"], entry["name"],
                                             tuple(" ".join(t.split()) for t in entry.get("topics", [])),
                                             tuple(items)))
    return concepts


def _has(variants, terms: set[str]) -> bool:
    return any(all(t in terms for t in variant) for variant in variants)


class CurriculumCatalogue:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.concepts = load_catalogue(self.path) if self.path.exists() else []
        self._name_terms = [set(tokens(c.name)) for c in self.concepts]
        self._topic_terms = [set(tokens(" ".join(c.topics))) for c in self.concepts]
        self._vectors = None
        self._vector_lock = threading.Lock()

    def _concept_vectors(self, scorer):
        with self._vector_lock:
            if self._vectors is None:
                texts = [f"{c.name}. " + "; ".join(c.topics[:TOPICS_IN_EMBEDDING]) for c in self.concepts]
                self._vectors = scorer.encode(texts) if texts else []
            return self._vectors

    def match_scores(self, query: str, concepts: QueryConcepts, scorer=None) -> list[tuple[float, float, float]]:
        """(match, sem, lex) per concept; sem is -1 when the embedding model is unavailable."""
        lex = self.weighted_coverage(concepts)
        sem = None
        if scorer is not None and self.concepts:
            vectors = self._concept_vectors(scorer)
            query_vector = scorer.encode([query]) if vectors else None
            if vectors and query_vector:
                sem = scorer.cosines(query_vector[0], vectors)
        if sem is None:
            return [(l, -1.0, l) for l in lex]
        return [(round(SEM_WEIGHT * s + LEX_WEIGHT * l, 4) if l > 0 else 0.0, s, l) for s, l in zip(sem, lex)]

    def _idf(self, variants) -> float:
        df = sum(1 for names, topics in zip(self._name_terms, self._topic_terms)
                 if _has(variants, names | topics))
        return math.log((len(self.concepts) + 1) / (df + 0.5)) if df else 0.0

    def weighted_coverage(self, concepts: QueryConcepts) -> list[float]:
        """Per concept: IDF-weighted share of the query found in its name or topic labels.

        Query words that appear in no concept at all (Roman Urdu filler, off-topic
        words) are left out of the total, so they neither help nor block a match.
        """
        weights = [self._idf(variants) for variants in concepts.concepts]
        total = sum(weights)
        if total <= 0:
            return [0.0] * len(self.concepts)
        scores = []
        for names, topics in zip(self._name_terms, self._topic_terms):
            got = 0.0
            for variants, w in zip(concepts.concepts, weights):
                if _has(variants, names):
                    got += NAME_WEIGHT * w
                elif _has(variants, topics):
                    got += TOPIC_WEIGHT * w
            scores.append(round(got / total, 4))
        return scores

    def mentions_topic(self, concepts: QueryConcepts) -> bool:
        """True when the query shares a word with any concept name or topic label."""
        return any(self.weighted_coverage(concepts))

    def _basics_match(self, query: str, concepts: QueryConcepts) -> tuple[float, CatalogueConcept] | None:
        """A "what is X" question goes straight to the reviewed introduction to X."""
        wanted = basics_concept_id(query, concepts)
        return next(((1.0, c) for c in self.concepts if c.id == wanted), None)

    def _scored_match(self, query: str, concepts: QueryConcepts, scorer) -> tuple[float, CatalogueConcept] | None:
        scores = self.match_scores(query, concepts, scorer)
        if not scores:
            return None
        best = max(range(len(scores)), key=lambda i: scores[i][0])
        match, sem, lex = scores[best]
        threshold = MIN_MATCH if sem >= 0 else MIN_LEXICAL_ONLY
        if match < threshold or lex <= 0:
            return None
        return match, self.concepts[best]

    def search(self, query: str, concepts: QueryConcepts, resource_type: ResourceType = ResourceType.any,
               scorer=None) -> list[SearchResult]:
        """The best-matching concept's resources, or nothing when no concept is a clear match."""
        best = self._basics_match(query, concepts) or self._scored_match(query, concepts, scorer)
        if best is None:
            return []
        match, concept = best
        results = []
        snippet = f"{concept.name}. Curriculum topics: " + "; ".join(concept.topics)[:400]
        for rtype, url, title in concept.items:
            if resource_type not in (ResourceType.any, rtype):
                continue
            results.append(SearchResult(
                title=title, url=url, snippet=snippet, provider=PROVIDER, resource_type=rtype,
                source=Source.local, relevance_score=match,
                classification_basis=f"catalogue:{concept.id}"))
        return results


_cache: dict[str, CurriculumCatalogue] = {}
_lock = threading.Lock()


def shared_catalogue(path: Path | str) -> CurriculumCatalogue:
    key = str(path)
    with _lock:
        if key not in _cache:
            _cache[key] = CurriculumCatalogue(path)
        return _cache[key]
