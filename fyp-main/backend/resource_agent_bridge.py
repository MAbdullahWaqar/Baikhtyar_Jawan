"""Pedagogical handoff to the local-first resource search. No LLM runs here.

The tutor's planner (Gemma, the shared model) already translates and enriches
the learner's question into an English `resource_query`. That query is searched
as given: the curriculum catalogue first, then the web (cache, YouTube,
Wikipedia, Tavily, DDGS/SearXNG) when the curriculum is not enough. Results are
filtered, ranked by S(d) = α·SEM + β·BM25F + γ·RRF, chosen as one video, one
article and one PDF for the learner's level, and their links are opened first.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

BACKEND_DIR = Path(__file__).resolve().parent
AGENT_ROOT = BACKEND_DIR / "resource_agent"

if str(AGENT_ROOT) not in sys.path:
    sys.path.insert(0, str(AGENT_ROOT))

try:
    from dotenv import load_dotenv
    load_dotenv(BACKEND_DIR / ".env")
    load_dotenv(AGENT_ROOT / ".env")
except Exception:
    pass

from src.agent.resource_search import find_resources_sync
from src.utils.url_utils import is_probably_url
from src.agent.resource_agent import (
    is_people_profile_or_cv,
    is_shop_or_buy_page,
)
from src.models.resource_search import SearchResult, Source
from src.tools.curriculum_catalogue import shared_catalogue
from src.tools.ddgs_provider import SearchProvider
from src.tools.resource_ranking import load_alias_groups, query_concepts
from src.utils.resource_search_config import load_resource_search_settings

_SEARCH_TYPE_MAP = {"video": "Video", "pdf": "PDF", "book": "Book", "webpage": "Article"}
LOCAL_FIRST_LIMIT = 3  # one video + one article + one PDF
EXCERPT_CHARS = 650

# None means the web chain from environment settings; tests inject a fake provider here.
_web_provider: Optional[SearchProvider] = None


def is_topic_question(query: str) -> bool:
    """True when the message names something in the curriculum, so small talk gets no resources."""
    settings = load_resource_search_settings()
    concepts = query_concepts(query or "", load_alias_groups(settings.alias_file))
    return shared_catalogue(settings.catalogue_path).mentions_topic(concepts)


def search_result_to_handoff(result: SearchResult) -> Optional[Dict[str, str]]:
    url, title = result.url.strip(), result.title.strip()
    if not is_probably_url(url) or not title:
        return None
    if is_shop_or_buy_page(url, title) or is_people_profile_or_cv(url, title):
        return None
    if result.source == Source.local and result.origin != "catalogue":
        source = "Curriculum library"
    else:
        source = (urlsplit(url).hostname or "web").removeprefix("www.")
    item = {
        "type": _SEARCH_TYPE_MAP.get(result.resource_type.value, "Article"),
        "title": title,
        "source": source,
        "url": url,
    }
    # Evidence for the tutor: the transcript excerpt or the search snippet.
    excerpt = (result.snippet or "").strip()
    if excerpt:
        item["excerpt"] = excerpt[:EXCERPT_CHARS]
    # Provenance for the demo page (the tutor's prompt uses only title and excerpt).
    item["origin"] = result.origin or ("catalogue" if result.source == Source.local else result.provider)
    item["provider"] = result.provider
    if result.retrieval_ms is not None:
        item["retrieval_ms"] = round(result.retrieval_ms, 1)
    if result.verify_ms is not None:
        item["verify_ms"] = round(result.verify_ms, 1)
    if result.link_status:
        item["link_status"] = result.link_status
    if result.relevance_score is not None:
        item["score"] = round(result.relevance_score, 3)
    return item


def _search(query: str, skill_level: Optional[str] = None) -> Tuple[List[Dict[str, str]], Optional[float], str]:
    """Run the local-first search once. Returns (items, seconds, status)."""
    try:
        response = find_resources_sync(query, limit=LOCAL_FIRST_LIMIT, provider=_web_provider,
                                       skill_level=skill_level)
    except Exception as exc:
        # Resource failures must not discard the tutor's answer. Do not log
        # response bodies or secrets.
        print(f"[ResourceAgent] Local-first search unavailable ({type(exc).__name__})")
        return [], None, "unavailable"
    items = [item for item in map(search_result_to_handoff, response.results) if item]
    seconds = round(response.total_elapsed_ms / 1000, 2)
    for item in items:  # the same search summary on every item, so it survives the tutor graph unchanged
        item["search_total_ms"] = round(response.total_elapsed_ms, 1)
        item["routing"] = response.routing_decision
        item["stage_ms"] = {k: round(v, 1) for k, v in response.stage_elapsed_ms.items()}
    local_count = sum(r.source == Source.local for r in response.results)
    error_codes = ",".join(f"{e.provider}:{e.code}" for e in response.errors) or "none"
    print(f"[ResourceAgent] Local-first: {response.routing_decision} | {seconds}s | "
          f"{local_count} curriculum + {len(response.results) - local_count} web | errors={error_codes}")
    if items:
        status = "ready"
    elif response.errors:
        status = "unavailable"
    else:
        status = "empty"
    return items, seconds, status


def lookup_resources(topic: str, skill_level: str = "Beginner") -> tuple[List[Dict[str, str]], str]:
    """Search for the tutor's English resource query exactly as the planner wrote it.

    `skill_level` (Beginner/Intermediate/Advanced) nudges which video, article
    and PDF are chosen; it never changes the search itself.
    """
    query = (topic or "").strip() or "automotive electrical"
    items, _, status = _search(query, skill_level)
    return items, status


def fetch_resources(topic: str, skill_level: str = "Beginner") -> List[Dict[str, str]]:
    items, _ = lookup_resources(topic, skill_level=skill_level)
    return items


def fetch_resource_comparison(topic: str, skill_level: str = "Beginner") -> Dict[str, Any]:
    """Compatibility adapter for existing callers that read the legacy keys.

    There is now a single, LLM-free search path, so both legacy key pairs
    (`tavily_only_*` and `qwen_tavily_*`) carry the same results and latency.
    """
    query = (topic or "").strip() or "automotive electrical"
    items, seconds, _ = _search(query, skill_level)
    return {
        "tavily_only_resources": items,
        "tavily_only_latency_s": seconds,
        "qwen_tavily_resources": list(items),
        "qwen_tavily_latency_s": seconds,
    }
