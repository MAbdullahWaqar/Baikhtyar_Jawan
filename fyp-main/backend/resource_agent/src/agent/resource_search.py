"""Local-first resource search: curriculum JSON first, the web only when local is insufficient.

This is the deterministic (no LLM) integration point for the tutor.
  ① local curriculum catalogue (`LocalResourceIndex`, built from
    `config/recommendation.json` data paths)
  ③ web result cache (SQLite, see tools/web_cache.py)
  ④ web retrieval (see tools/web_providers.py): YouTube API, Wikipedia, Tavily,
    then DDGS / SearXNG as free fallback with engine cooldown
  ⑤ merge + dedupe (a URL found by several sources keeps every rank for RRF)
  ⑥ filter (tools/result_filters.py): shops, CVs, social media, mirrors, wrong language
  ⑦ rank (tools/hybrid_ranking.py): S(d) = α·SEM + β·BM25F + γ·RRF
  ⑧ select (tools/resource_selection.py): 1 video + 1 article + 1 PDF, level-adjusted
  ⑨ verify (tools/link_check.py): open the chosen links, replace dead ones, then cache
"""
from __future__ import annotations

import asyncio
import sqlite3
import time
from threading import Lock

from ..models.resource_search import (ProviderAttempt, ProviderSearchOutcome, ResourceSearchResponse,
                                      ResourceType, SearchResult, Source)
from ..tools.ddgs_provider import DDGSProvider, SearchProvider, run_sync  # noqa: F401 (tests patch it)
from ..tools.local_resources import LocalResourceIndex
from ..tools.web_cache import WebResultCache
from ..tools.web_providers import WebRetrieval
from ..tools.curriculum_catalogue import PROVIDER as CATALOGUE_PROVIDER, shared_catalogue
from ..tools.hybrid_ranking import Candidate, hybrid_rank, shared_scorer
from ..tools.link_check import LinkChecker, shared_checker
from ..tools.resource_ranking import (QueryConcepts, dedupe_key, expand_for_local_index, infer_language,
                                      infer_type, lexical_score, load_alias_groups, query_concepts)
from ..tools.result_filters import filter_results, summarize
from ..tools.resource_selection import CATEGORIES, apply_level, category, select
from ..utils.recommendation_config import load_recommendation_config
from ..utils.resource_search_config import ResourceSearchSettings, load_resource_search_settings

MAX_QUERY_CHARS = 2000
LOCAL_PROVIDER = "local_catalogue"
WEB_CACHE_PROVIDER = "web_cache"

_default_index: LocalResourceIndex | None = None
_default_index_lock = Lock()
_default_caches: dict[tuple[str, float], WebResultCache] = {}


def default_web_cache(settings: ResourceSearchSettings) -> WebResultCache | None:
    """One shared cache per (path, ttl). A cache that cannot be opened is skipped, not fatal."""
    key = (str(settings.web_cache_path), settings.web_cache_ttl_hours)
    with _default_index_lock:
        if key not in _default_caches:
            try:
                _default_caches[key] = WebResultCache(settings.web_cache_path, settings.web_cache_ttl_hours)
            except (OSError, sqlite3.Error):
                return None
        return _default_caches[key]


def default_local_index() -> LocalResourceIndex:
    global _default_index
    with _default_index_lock:
        if _default_index is None:
            _default_index = LocalResourceIndex(load_recommendation_config().resolved_paths())
        return _default_index


def _normalize_language(language: str | None) -> str | None:
    if not language:
        return None
    lowered = language.strip().casefold().replace("_", "-")
    if lowered in ("ur", "ur-pk", "urdu"):
        return "ur"
    if lowered in ("roman-ur", "roman-urdu"):
        return "roman-ur"
    return lowered.split("-")[0]


def _language_ok(requested: str | None, detected: str) -> bool:
    # Only Urdu script is detectable; Roman Urdu and English both look "unknown".
    if not requested or requested == "roman-ur" or detected == "unknown":
        return True
    return detected == requested


def _local_search(index: LocalResourceIndex, query: str, concepts: QueryConcepts, limit: int,
                  min_relevance: float, language: str | None,
                  resource_type: ResourceType) -> tuple[str, list[tuple[int, SearchResult]]]:
    actual_query = expand_for_local_index(query, concepts)
    hits = index.search(actual_query, limit=max(limit * 5, 25), anchor=actual_query)
    kept = []
    for position, hit in enumerate(hits):
        rtype, type_basis = infer_type(hit["url"], hit["title"])
        detected, language_basis = infer_language(f"{hit['title']} {hit['description']}")
        if resource_type != ResourceType.any and rtype != resource_type:
            continue
        if not _language_ok(language, detected):
            continue
        score = lexical_score(concepts, hit["title"], hit["description"])
        if score < min_relevance:
            continue
        kept.append((position, SearchResult(
            title=hit["title"], url=hit["url"], snippet=hit["description"], provider=LOCAL_PROVIDER,
            resource_type=rtype, language=detected, source=Source.local, relevance_score=score,
            classification_basis=f"{type_basis};{language_basis};title:{hit.get('title_kind', 'provided')}",
            provider_score=hit["relevance_score"], provider_score_kind="local_bm25_normalized")))
    kept.sort(key=lambda pair: (-(pair[1].relevance_score or 0), pair[0]))
    return actual_query, kept[:limit]


def _attempt(outcome: ProviderSearchOutcome) -> ProviderAttempt:
    return ProviderAttempt(provider=outcome.provider, status=outcome.status,
                           elapsed_ms=outcome.elapsed_ms, result_count=len(outcome.results),
                           configured_deadline_seconds=outcome.configured_deadline_seconds,
                           error=outcome.error)


TYPED_SEARCH = {"video": (ResourceType.video, ""), "article": (ResourceType.webpage, ""),
                "pdf": (ResourceType.pdf, " filetype:pdf")}


class _Run:
    """Mutable bookkeeping for one find_resources call."""

    def __init__(self):
        self.stage_ms: dict[str, float] = {}
        self.actual_queries: dict[str, str] = {}
        self.warnings: list[str] = []
        self.errors, self.attempts = [], []
        self.pending_cache: list[tuple[str, ResourceType, list[SearchResult]]] = []

    def timed(self, name: str, started: float):
        self.stage_ms[name] = self.stage_ms.get(name, 0.0) + (time.perf_counter() - started) * 1000


async def _web_step(run: _Run, text: str, lang: str | None, rtype: ResourceType, limit: int,
                    settings: ResourceSearchSettings, provider: SearchProvider | None,
                    cache: WebResultCache | None) -> list[SearchResult]:
    """③ cache lookup, then ④ web retrieval on a miss."""
    if cache is not None:
        t = time.perf_counter()
        hit = await asyncio.to_thread(cache.get, text, lang, rtype.value)
        lookup_ms = round((time.perf_counter() - t) * 1000, 1)
        run.timed("web_cache_lookup", t)
        if hit is not None:
            results, cached_from, age = hit
            for r in results:
                r.origin, r.retrieval_ms = WEB_CACHE_PROVIDER, lookup_ms
            run.actual_queries[f"{WEB_CACHE_PROVIDER}:{rtype.value}" if rtype != ResourceType.any
                               else WEB_CACHE_PROVIDER] = text
            run.attempts.append(ProviderAttempt(provider=WEB_CACHE_PROVIDER, status="success",
                                                elapsed_ms=lookup_ms,
                                                result_count=len(results)))
            run.warnings.append(f"Web results served from cache ({', '.join(cached_from)}; "
                                f"{age / 3600:.1f} h old).")
            return results
    provider = provider or WebRetrieval.from_settings(settings)
    t = time.perf_counter()
    outcome = await provider.search(text, limit, lang, rtype)
    run.timed("web_search", t)
    run.warnings.extend(outcome.warnings)
    for child in outcome.children or [outcome]:
        run.actual_queries[child.provider] = child.actual_query
        run.attempts.append(_attempt(child))
        if child.error:
            run.errors.append(child.error)
    if outcome.children and outcome.error:
        run.errors.append(outcome.error)
    # Each result carries the time of the provider call that found it.
    provider_ms = {child.provider: child.elapsed_ms for child in outcome.children or [outcome]}
    for r in outcome.results:
        r.origin = r.provider
        r.retrieval_ms = round(provider_ms.get(r.provider, outcome.elapsed_ms), 1)
    if cache is not None and outcome.results and not outcome.error:
        run.pending_cache.append((text, rtype, outcome.results))
    return outcome.results


def _provider_ranks(results: list[SearchResult], label: str = "") -> list[tuple[SearchResult, tuple[str, int]]]:
    """Rank of each result inside its own provider's list (the merged list keeps provider order)."""
    seen: dict[str, int] = {}
    out = []
    for r in results:
        key = f"{r.provider}{label}"
        seen[key] = seen.get(key, 0) + 1
        out.append((r, (key, seen[key])))
    return out


def _reason(r: SearchResult, weights: tuple[float, float, float], semantic: bool) -> str:
    where = ("Reviewed resource catalogue" if r.origin == "catalogue" else
             "Curriculum transcript index" if r.source == Source.local else
             f"Cached web result from {r.provider}" if r.origin == WEB_CACHE_PROVIDER else
             f"Web result from {r.provider}")
    c = r.score_components or {}
    parts = [f"BM25F {c.get('bm25f', 0):.2f}", f"RRF {c.get('rrf', 0):.2f}"]
    if semantic and "sem" in c:
        parts.insert(0, f"SEM {c['sem']:.2f}")
    level = c.get("level_adjustment")
    extra = f"; level adjustment {level:+.2f}" if level else ""
    return f"{where}; score {r.relevance_score:.2f} from {', '.join(parts)}{extra}."


async def find_resources(query: str, *, limit: int = 5, language: str | None = None,
                         resource_type: str | ResourceType = "any", local_first: bool = True,
                         settings: ResourceSearchSettings | None = None,
                         index: LocalResourceIndex | None = None,
                         provider: SearchProvider | None = None,
                         cache: WebResultCache | None = None,
                         skill_level: str | None = None,
                         link_checker: LinkChecker | None = None) -> ResourceSearchResponse:
    """Curriculum catalogue first; the web only when the catalogue is not enough.

    "Not enough" means fewer than `local_min_match_count` relevant matches, or
    (with diversity on) no curriculum video, article or PDF for this topic.
    A `provider` argument replaces the web chain with one provider (tests,
    benchmarks). `skill_level` (beginner/intermediate/advanced) nudges ⑧.

    Raises ValueError for an empty/oversized query, limit outside 1..20, or an
    unknown resource_type. Provider failures are returned in `errors`, never raised.
    """
    started = time.perf_counter()
    text = query.strip() if isinstance(query, str) else ""
    if not text or len(text) > MAX_QUERY_CHARS:
        raise ValueError(f"query must be 1..{MAX_QUERY_CHARS} characters")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
        raise ValueError("limit must be an integer in 1..20")
    rtype = ResourceType(resource_type)
    settings = settings or load_resource_search_settings()
    lang = _normalize_language(language)
    diverse = settings.diversity_enabled and rtype == ResourceType.any
    run = _Run()
    if lang == "ur":
        run.warnings.append("Urdu matching is Unicode lexical matching plus the alias map; "
                            "SEM uses an English embedding model.")
    elif lang == "roman-ur":
        run.warnings.append("Roman Urdu matching uses lexical terms and the editable alias map only.")

    t = time.perf_counter()
    concepts = query_concepts(text, load_alias_groups(settings.alias_file))
    run.timed("query_preparation", t)

    # ① Local curriculum catalogue.
    local: list[tuple[int, SearchResult]] = []
    if local_first:
        if index is None:
            t = time.perf_counter()
            index = await asyncio.to_thread(default_local_index)
            run.timed("local_index_load", t)
        if settings.catalogue_path:
            t = time.perf_counter()
            catalogue = await asyncio.to_thread(shared_catalogue, settings.catalogue_path)
            scorer = shared_scorer(settings.embedding_model, settings.embedding_cache_dir) \
                if settings.semantic_enabled else None
            hits = [r for r in await asyncio.to_thread(catalogue.search, text, concepts, rtype, scorer)
                    if _language_ok(lang, r.language)]
            catalogue_ms = round((time.perf_counter() - t) * 1000, 1)
            run.timed("catalogue_search", t)
            for r in hits:
                r.origin, r.retrieval_ms = "catalogue", catalogue_ms
            run.actual_queries[CATALOGUE_PROVIDER] = text
            local = list(enumerate(hits))
        t = time.perf_counter()
        run.actual_queries[LOCAL_PROVIDER], transcripts = await asyncio.to_thread(
            _local_search, index, text, concepts, limit, settings.local_min_relevance, lang, rtype)
        index_ms = round((time.perf_counter() - t) * 1000, 1)
        run.timed("local_search", t)
        for _, r in transcripts:
            r.origin, r.retrieval_ms = "curriculum_index", index_ms
        local += transcripts
        if index.diagnostics:
            run.warnings.append("Local catalogue diagnostics: " + ", ".join(index.diagnostics))
        local_types = {category(r) for _, r in local}
        missing_types = [c for c in CATEGORIES if c not in local_types] if diverse else []
        if len(local) >= settings.local_min_match_count and not missing_types:
            routing = "local_only"
            reason = (f"{len(local)} curriculum match(es) scored >= {settings.local_min_relevance}, "
                      f"meeting the minimum of {settings.local_min_match_count}.")
        elif len(local) >= settings.local_min_match_count:
            routing = "web_supplement"
            reason = (f"{len(local)} curriculum match(es) found, but none of type "
                      f"{'/'.join(missing_types)}, so the web was searched for them.")
        else:
            routing = "web_supplement"
            reason = (f"Only {len(local)} curriculum match(es) scored >= {settings.local_min_relevance}; "
                      f"minimum is {settings.local_min_match_count}, so the web was searched.")
    else:
        routing, reason = "web_only", "local_first was disabled by the caller."

    # ③ + ④ Web (cache first). An explicit provider skips the shared cache unless one is passed.
    if cache is None and provider is None and settings.web_cache_enabled:
        cache = default_web_cache(settings)
    web_lists: list[tuple[str, list[SearchResult]]] = []
    if routing != "local_only":
        web_lists.append(("", await _web_step(run, text, lang, rtype, limit, settings, provider, cache)))
        if diverse:
            have = {category(r) for _, r in local} | {
                category(r) for _, rows in web_lists for r in rows if not filter_results([r], lang)[1]}
            for missing in (c for c in CATEGORIES if c not in have):
                typed, suffix = TYPED_SEARCH[missing]
                rows = await _web_step(run, text + suffix, lang, typed, limit, settings, provider, cache)
                web_lists.append((f":{missing}", [r for r in rows if category(r) == missing]))

    # ⑤ Merge + dedupe. Local first, so a shared URL keeps the curriculum copy.
    t = time.perf_counter()
    merged: dict[str, Candidate] = {}
    entries = [(r, (r.origin or LOCAL_PROVIDER, position + 1)) for position, r in local]
    for label, rows in web_lists:
        entries += _provider_ranks(rows, label)
    duplicates = 0
    for result, rank in entries:
        key = dedupe_key(result.url)
        if key in merged:
            duplicates += 1
            merged[key].ranks.append(rank)
        else:
            merged[key] = Candidate(result.model_copy(), [rank])
    if duplicates:
        run.warnings.append(f"Merged {duplicates} duplicate URL result(s); their ranks are fused by RRF.")
    run.timed("merge_dedupe", t)

    # ⑥ Filter.
    t = time.perf_counter()
    kept_results, removed = filter_results([c.result for c in merged.values()], lang)
    kept_ids = {id(r) for r in kept_results}
    candidates = [c for c in merged.values() if id(c.result) in kept_ids]
    if removed:
        run.warnings.append(f"Filtered out {len(removed)} result(s): {summarize(removed)}.")
    run.timed("filter", t)

    # ⑦ Rank.
    t = time.perf_counter()
    scorer = shared_scorer(settings.embedding_model, settings.embedding_cache_dir) \
        if settings.semantic_enabled else None
    ranking = await asyncio.to_thread(hybrid_rank, text, concepts, candidates, alpha=settings.rank_alpha,
                                      beta=settings.rank_beta, gamma=settings.rank_gamma, scorer=scorer)
    if ranking.note:
        run.warnings.append(ranking.note)
    if ranking.dropped_unrelated:
        run.warnings.append(f"Dropped {ranking.dropped_unrelated} web result(s) sharing no terms "
                            "with the query and not semantically close to it.")
    run.timed("rank", t)

    # ⑧ Select.
    t = time.perf_counter()
    ranked = apply_level(ranking.ranked, skill_level)
    selection = select(ranked, limit, diverse)
    if diverse and selection.missing and selection.chosen:
        run.warnings.append("No suitable " + "/".join(selection.missing) + " found for this topic.")
    run.timed("select", t)

    # ⑨ Verify the chosen links, replacing dead ones from the same type, then cache.
    chosen = selection.chosen
    broken: set[str] = set()
    if settings.verify_links and chosen:
        t = time.perf_counter()
        checker = link_checker or shared_checker(settings.verify_timeout_seconds)
        to_check, final = list(chosen), []
        for _ in range(3):
            statuses = await asyncio.to_thread(checker.check_all, to_check)
            if statuses and all(s.network_failure for s in statuses):
                run.warnings.append("Link check skipped: no site could be reached from this machine.")
                final += to_check
                break
            replacements = []
            for result, status in zip(to_check, statuses):
                result.verify_ms = status.elapsed_ms
                if status.ok:
                    result.link_status = status.status
                    final.append(result)
                    continue
                broken.add(dedupe_key(result.url))
                pool = selection.backups.get(category(result) if diverse else "any", [])
                if pool:
                    replacements.append(pool.pop(0))
            if not replacements:
                break
            to_check = replacements
        position = {id(r): i for i, r in enumerate(ranked)}
        chosen = sorted(final, key=lambda r: position.get(id(r), 999))
        if broken:
            run.warnings.append(f"Removed {len(broken)} link(s) that did not open; replaced where possible.")
        run.timed("verify_links", t)
    for text_key, typed, rows in run.pending_cache:
        good = [r for r in rows if dedupe_key(r.url) not in broken]
        await asyncio.to_thread(cache.put, text_key, lang, typed.value, good,
                                sorted({r.provider for r in good}))

    weights = (settings.rank_alpha, settings.rank_beta, settings.rank_gamma)
    for r in chosen:
        r.recommendation_reason = _reason(r, weights, ranking.semantic_used)

    return ResourceSearchResponse(
        original_query=text, actual_queries=run.actual_queries, results=chosen,
        routing_decision=routing, routing_reason=reason, providers_attempted=run.attempts,
        stage_elapsed_ms={k: round(v, 3) for k, v in run.stage_ms.items()},
        total_elapsed_ms=round((time.perf_counter() - started) * 1000, 3),
        warnings=list(dict.fromkeys(run.warnings)), errors=run.errors)


def find_resources_sync(query: str, **kwargs) -> ResourceSearchResponse:
    """Blocking wrapper for Flask/thread-pool callers."""
    return run_sync(find_resources(query, **kwargs))
