"""⑦ Rank: S(d) = α·SEM + β·BM25F + γ·RRF.

SEM    cosine similarity between the query and "title. snippet" (MiniLM, the
       embedding model the RAG and memory agents already use; never downloaded
       here). When it cannot be loaded, the other two weights are rescaled.
BM25F  BM25 over two fields, title weighted above snippet. Each query concept
       counts once, matched through any of its alias variants.
RRF    reciprocal rank fusion of the result's position in every provider list
       it appeared in (curriculum catalogue, YouTube, Wikipedia, Tavily, DDGS, ...).

All three are scaled to [0, 1], so S is in [0, 1]. The components are stored
on each result (`score_components`) so a ranking can always be explained.
"""
from __future__ import annotations

import math
import threading
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from ..models.resource_search import SearchResult, Source
from .resource_ranking import QueryConcepts, lexical_score, tokens

FIELD_WEIGHTS = {"title": 2.0, "snippet": 1.0}
FIELD_B = {"title": 0.75, "snippet": 0.75}
K1 = 1.2
RRF_K = 60
SNIPPET_CHARS = 400
# A web result with no query term in title or snippet is kept only when it is
# semantically close to the query (e.g. a synonym the alias map does not know).
MIN_SEMANTIC_WITHOUT_TERMS = 0.45


@dataclass
class Candidate:
    result: SearchResult
    # (list name, 1-based rank) for every provider list this URL appeared in.
    ranks: list[tuple[str, int]] = field(default_factory=list)


def _concept_tf(concept, field_tokens: list[str], counts: Counter) -> int:
    """Occurrences of the concept in a field (best variant; a phrase counts by its rarest word)."""
    best = 0
    for variant in concept:
        best = max(best, min(counts[t] for t in variant))
    return best


def bm25f(concepts: QueryConcepts, candidates: list[Candidate]) -> list[float]:
    """Field-weighted BM25 scaled by the best candidate, so the top match scores 1."""
    if not candidates or not len(concepts):
        return [0.0] * len(candidates)
    fields = []
    for c in candidates:
        title = tokens(c.result.title)
        snippet = tokens(c.result.snippet[:SNIPPET_CHARS * 2])
        fields.append({"title": (title, Counter(title)), "snippet": (snippet, Counter(snippet))})
    avg = {f: max(1.0, sum(len(d[f][0]) for d in fields) / len(fields)) for f in FIELD_WEIGHTS}
    n = len(candidates)
    tfs = [[{f: _concept_tf(concept, *d[f]) for f in FIELD_WEIGHTS} for concept in concepts.concepts]
           for d in fields]
    df = [sum(1 for doc in tfs if any(doc[i].values())) for i in range(len(concepts))]
    idf = [math.log(1 + (n - d + 0.5) / (d + 0.5)) for d in df]
    raw = []
    for doc, d in zip(tfs, fields):
        score = 0.0
        for i, per_field in enumerate(doc):
            weighted = sum(FIELD_WEIGHTS[f] * tf / (1 - FIELD_B[f] + FIELD_B[f] * len(d[f][0]) / avg[f])
                           for f, tf in per_field.items())
            score += idf[i] * weighted / (K1 + weighted) if weighted else 0.0
        raw.append(score)
    top = max(raw)
    return [round(s / top, 4) if top > 0 else 0.0 for s in raw]


def rrf(candidates: list[Candidate], k: int = RRF_K) -> list[float]:
    raw = [sum(1.0 / (k + rank) for _, rank in c.ranks) for c in candidates]
    top = max(raw, default=0.0)
    return [round(s / top, 4) if top > 0 else 0.0 for s in raw]


class SemanticScorer:
    """Lazy MiniLM loader. Uses only files already on disk; never downloads."""

    def __init__(self, model_name: str, cache_dir: str = ""):
        self.model_name = model_name
        self.cache_dir = cache_dir
        self._encode = None
        self._lock = threading.Lock()
        self.unavailable_reason: str | None = None

    def _load(self):
        if self._encode or self.unavailable_reason:
            return
        if self.cache_dir and Path(self.cache_dir).is_dir():
            try:  # the memory agent's hash-verified copy of the same model
                from baikhtyar_memory.embeddings import LocalEmbeddings
                model = LocalEmbeddings(Path(self.cache_dir), self.model_name)
                model.embed_query("warm up")
                self._encode = lambda texts: model.embed_documents(texts)
                return
            except Exception:  # noqa: BLE001 - fall through to the Hugging Face cache
                pass
        try:
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer(self.model_name, device="cpu", local_files_only=True)
            self._encode = lambda texts: model.encode(texts, normalize_embeddings=True).tolist()
        except Exception as exc:  # noqa: BLE001 - missing package or weights
            self.unavailable_reason = f"embedding model not available locally ({type(exc).__name__})"

    def encode(self, texts: list[str]) -> list[list[float]] | None:
        with self._lock:
            self._load()
            if not self._encode:
                return None
            return self._encode(texts)

    @staticmethod
    def cosines(query_vector: list[float], vectors: list[list[float]]) -> list[float]:
        q_norm = math.sqrt(sum(x * x for x in query_vector)) or 1.0
        out = []
        for v in vectors:
            v_norm = math.sqrt(sum(x * x for x in v)) or 1.0
            cosine = sum(a * b for a, b in zip(query_vector, v)) / (q_norm * v_norm)
            out.append(round(max(0.0, cosine), 4))
        return out

    def similarities(self, query: str, texts: list[str]) -> list[float] | None:
        vectors = self.encode([query, *texts])
        if vectors is None:
            return None
        return self.cosines(vectors[0], vectors[1:])


_scorers: dict[tuple[str, str], SemanticScorer] = {}
_scorers_lock = threading.Lock()


def shared_scorer(model_name: str, cache_dir: str = "") -> SemanticScorer:
    """One model per process: loading MiniLM takes a second or two."""
    with _scorers_lock:
        key = (model_name, cache_dir)
        if key not in _scorers:
            _scorers[key] = SemanticScorer(model_name, cache_dir)
        return _scorers[key]


@dataclass
class RankOutcome:
    ranked: list[SearchResult]
    dropped_unrelated: int
    semantic_used: bool
    note: str | None = None


def hybrid_rank(query: str, concepts: QueryConcepts, candidates: list[Candidate], *,
                alpha: float, beta: float, gamma: float,
                scorer: SemanticScorer | None = None) -> RankOutcome:
    if not candidates:
        return RankOutcome([], 0, False)
    sem = None
    note = None
    if scorer is not None and alpha > 0:
        texts = [f"{c.result.title}. {c.result.snippet[:SNIPPET_CHARS]}" for c in candidates]
        sem = scorer.similarities(query, texts)
        if sem is None:
            note = f"SEM skipped: {scorer.unavailable_reason}; ranked by BM25F and RRF only."
    lexical = bm25f(concepts, candidates)
    fused = rrf(candidates)
    weights = {"sem": alpha if sem is not None else 0.0, "bm25f": beta, "rrf": gamma}
    total = sum(weights.values()) or 1.0

    scored, dropped = [], 0
    for i, c in enumerate(candidates):
        r = c.result
        coverage = lexical_score(concepts, r.title, r.snippet)
        s = sem[i] if sem is not None else None
        if r.source == Source.web and coverage == 0 and (s is None or s < MIN_SEMANTIC_WITHOUT_TERMS):
            dropped += 1
            continue
        parts = {"bm25f": lexical[i], "rrf": fused[i], "term_coverage": coverage}
        if s is not None:
            parts["sem"] = s
        r.relevance_score = round((weights["sem"] * (s or 0.0) + weights["bm25f"] * lexical[i]
                                   + weights["rrf"] * fused[i]) / total, 4)
        r.score_components = parts
        best_rank = min((rank for _, rank in c.ranks), default=999)
        scored.append((-r.relevance_score, 0 if r.source == Source.local else 1, best_rank, i, r))
    scored.sort(key=lambda row: row[:4])
    return RankOutcome([row[4] for row in scored], dropped, sem is not None, note)
