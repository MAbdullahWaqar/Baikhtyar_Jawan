"""Local-first resource search: curriculum JSON first, DDGS only when local is insufficient.

This is the deterministic (no LLM) integration point for the tutor. The local
catalogue is the same read-only `LocalResourceIndex` the Qwen controller uses,
built from `config/recommendation.json` data paths.
"""
from __future__ import annotations

import asyncio
import time
from threading import Lock

from ..models.resource_search import (ProviderAttempt, ProviderSearchOutcome, ResourceSearchResponse,
                                      ResourceType, SearchResult, Source)
from ..tools.ddgs_provider import DDGSProvider, SearchProvider, run_sync
from ..tools.local_resources import LocalResourceIndex
from ..tools.resource_ranking import (QueryConcepts, dedupe_key, expand_for_local_index, infer_language,
                                      infer_type, lexical_score, load_alias_groups, query_concepts,
                                      rank_results)
from ..utils.recommendation_config import load_recommendation_config
from ..utils.resource_search_config import ResourceSearchSettings, load_resource_search_settings

MAX_QUERY_CHARS = 2000
LOCAL_PROVIDER = "local_catalogue"

_default_index: LocalResourceIndex | None = None
_default_index_lock = Lock()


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


async def find_resources(query: str, *, limit: int = 5, language: str | None = None,
                         resource_type: str | ResourceType = "any", local_first: bool = True,
                         settings: ResourceSearchSettings | None = None,
                         index: LocalResourceIndex | None = None,
                         provider: SearchProvider | None = None) -> ResourceSearchResponse:
    """Search the curriculum catalogue first; supplement with DDGS only when too few match.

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

    stage_ms: dict[str, float] = {}
    actual_queries: dict[str, str] = {}
    warnings: list[str] = []
    errors, attempts = [], []
    if lang == "ur":
        warnings.append("Urdu matching is Unicode lexical matching plus the alias map, not semantic search.")
    elif lang == "roman-ur":
        warnings.append("Roman Urdu matching uses lexical terms and the editable alias map only.")

    t = time.perf_counter()
    concepts = query_concepts(text, load_alias_groups(settings.alias_file))
    stage_ms["query_preparation"] = (time.perf_counter() - t) * 1000

    local: list[tuple[int, SearchResult]] = []
    if local_first:
        if index is None:
            t = time.perf_counter()
            index = await asyncio.to_thread(default_local_index)
            stage_ms["local_index_load"] = (time.perf_counter() - t) * 1000
        t = time.perf_counter()
        actual_queries[LOCAL_PROVIDER], local = await asyncio.to_thread(
            _local_search, index, text, concepts, limit, settings.local_min_relevance, lang, rtype)
        stage_ms["local_search"] = (time.perf_counter() - t) * 1000
        if index.diagnostics:
            warnings.append("Local catalogue diagnostics: " + ", ".join(index.diagnostics))
        if len(local) >= settings.local_min_match_count:
            routing = "local_only"
            reason = (f"{len(local)} curriculum match(es) scored >= {settings.local_min_relevance}, "
                      f"meeting the minimum of {settings.local_min_match_count}.")
        else:
            routing = "web_supplement"
            reason = (f"Only {len(local)} curriculum match(es) scored >= {settings.local_min_relevance}; "
                      f"minimum is {settings.local_min_match_count}, so DDGS was queried.")
    else:
        routing, reason = "web_only", "local_first was disabled by the caller."

    web: list[tuple[int, SearchResult]] = []
    if routing != "local_only":
        provider = provider or DDGSProvider.from_settings(settings)
        t = time.perf_counter()
        # Ask for a full page: some web rows may duplicate local results or be dropped.
        outcome = await provider.search(text, limit, lang, rtype)
        stage_ms["web_search"] = (time.perf_counter() - t) * 1000
        actual_queries[provider.name] = outcome.actual_query
        attempts.append(_attempt(outcome))
        warnings.extend(outcome.warnings)
        if outcome.error:
            errors.append(outcome.error)
        web = [(i, r) for i, r in enumerate(outcome.results) if _language_ok(lang, r.language)]

    t = time.perf_counter()
    positions, unique, seen = {}, [], set()
    for position, result in [*local, *web]:  # local first, so a shared URL keeps the local copy
        key = dedupe_key(result.url)
        if key in seen:
            continue
        seen.add(key)
        positions[id(result)] = position
        unique.append(result)
    if len(local) + len(web) > len(unique):
        warnings.append(f"Removed {len(local) + len(web) - len(unique)} duplicate URL result(s).")
    ranked = rank_results(concepts, [(positions[id(r)], r) for r in unique])
    unrelated = {id(r) for r in ranked if r.source == Source.web and not r.relevance_score}
    if unrelated:
        warnings.append(f"Dropped {len(unrelated)} web result(s) sharing no terms with the query.")
        ranked = [r for r in ranked if id(r) not in unrelated]
    for r in ranked:
        r.recommendation_reason = (
            "Curriculum catalogue match: query terms/aliases found in the topic label or transcript excerpt."
            if r.source == Source.local else
            "DDGS result ranked by query-term overlap in its title (70%) and snippet (30%).")
    stage_ms["deduplicate_and_rank"] = (time.perf_counter() - t) * 1000

    return ResourceSearchResponse(
        original_query=text, actual_queries=actual_queries, results=ranked[:limit],
        routing_decision=routing, routing_reason=reason, providers_attempted=attempts,
        stage_elapsed_ms={k: round(v, 3) for k, v in stage_ms.items()},
        total_elapsed_ms=round((time.perf_counter() - started) * 1000, 3),
        warnings=warnings, errors=errors)


def find_resources_sync(query: str, **kwargs) -> ResourceSearchResponse:
    """Blocking wrapper for Flask/thread-pool callers."""
    return run_sync(find_resources(query, **kwargs))
