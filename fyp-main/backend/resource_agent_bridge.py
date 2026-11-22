"""Pedagogical handoff to local-first resource search, with legacy response keys.

Both paths search the curriculum JSON first and use DDGS only when the
curriculum is insufficient:
  * `tavily_only_*` (historical key name): deterministic `find_resources`.
  * `qwen_tavily_*` (historical key name): Qwen controller, DDGS web fallback.
"""

from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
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

from src.agent.recommendation_agent import RecommendationAgent
from src.agent.resource_search import find_resources_sync
from src.agent.resource_agent import (
    is_people_profile_or_cv,
    is_shop_or_buy_page,
    normalize_skill_level,
)
from src.models.resource_search import SearchResult, Source
from src.tools.ddgs_provider import SearchProvider

_TYPE_MAP = {
    "video": "Video",
    "book": "Curriculum Reference",
    "article": "Article",
}
_TYPE_ORDER = ("Video", "Curriculum Reference", "Article")
_SEARCH_TYPE_MAP = {"video": "Video", "pdf": "PDF", "book": "Book", "webpage": "Article"}
LOCAL_FIRST_LIMIT = 5

_agent: Optional[RecommendationAgent] = None
_agent_lock = Lock()
# None means DDGS from environment settings; tests inject a fake provider here.
_web_provider: Optional[SearchProvider] = None


def get_resource_agent() -> RecommendationAgent:
    global _agent
    with _agent_lock:
        if _agent is None:
            _agent = RecommendationAgent()
    return _agent


def _to_handoff_item(item: Dict[str, Any]) -> Optional[Dict[str, str]]:
    mapped = _TYPE_MAP.get((item.get("resource_type") or "article").lower(), "Article")
    url = (item.get("url") or "").strip()
    title = (item.get("title") or "").strip()
    if not url or not title:
        return None
    if is_shop_or_buy_page(url, title):
        return None
    if is_people_profile_or_cv(url, title):
        return None
    return {
        "type": mapped,
        "title": title,
        "source": (item.get("source") or "").strip() or "web",
        "url": url,
    }


def package_to_handoff(package: Dict[str, Any]) -> List[Dict[str, str]]:
    buckets: Dict[str, Dict[str, str]] = {}
    for raw in package.get("resources") or []:
        item = _to_handoff_item(raw)
        if item:
            buckets.setdefault(item["type"], item)
    out = [buckets[t] for t in _TYPE_ORDER if t in buckets]
    if len(out) < 3:
        seen = {x["url"] for x in out}
        for raw in package.get("resources") or []:
            item = _to_handoff_item(raw)
            if item and item["url"] not in seen:
                out.append(item)
                seen.add(item["url"])
            if len(out) >= 3:
                break
    return out[:3]


def search_result_to_handoff(result: SearchResult) -> Optional[Dict[str, str]]:
    url, title = result.url.strip(), result.title.strip()
    if not url or not title or is_shop_or_buy_page(url, title) or is_people_profile_or_cv(url, title):
        return None
    if result.source == Source.local:
        source = "Curriculum library"
    else:
        source = (urlsplit(url).hostname or "web").removeprefix("www.")
    return {
        "type": _SEARCH_TYPE_MAP.get(result.resource_type.value, "Article"),
        "title": title,
        "source": source,
        "url": url,
    }


def _run_local_first(query: str, agent: Optional[RecommendationAgent]) -> Tuple[List[Dict[str, str]], Optional[float]]:
    try:
        index = agent.index if agent is not None else None
        response = find_resources_sync(query, limit=LOCAL_FIRST_LIMIT, index=index, provider=_web_provider)
    except Exception as exc:
        print(f"[ResourceAgent] Local-first search unavailable ({type(exc).__name__})")
        return [], None
    items = [item for item in map(search_result_to_handoff, response.results) if item]
    seconds = round(response.total_elapsed_ms / 1000, 2)
    local_count = sum(r.source == Source.local for r in response.results)
    error_codes = ",".join(f"{e.provider}:{e.code}" for e in response.errors) or "none"
    print(f"[ResourceAgent] Local-first: {response.routing_decision} | {seconds}s | "
          f"{local_count} curriculum + {len(response.results) - local_count} web | errors={error_codes}")
    return items, seconds


def _run_qwen(agent: Optional[RecommendationAgent], query: str, level: str) -> Tuple[List[Dict[str, str]], Optional[float]]:
    if agent is None:
        return [], None
    try:
        result = agent.run(query, skill_level=level)
        pack = package_to_handoff(result.package.model_dump())
        seconds = round(float(result.total_latency_s), 2)
        print(f"[ResourceAgent] Qwen local-first: {result.package.status} | {seconds}s | {len(pack)} items")
        return pack, seconds
    except Exception as exc:
        # Resource failures must not discard a lesson already generated by the
        # pedagogical agent. Avoid logging sensitive response bodies or secrets.
        print(f"[ResourceAgent] Recommendation unavailable ({type(exc).__name__})")
        return [], None


def fetch_resources(topic: str, skill_level: str = "Beginner") -> List[Dict[str, str]]:
    """Return the Qwen local-first recommendations in the established tutor format."""
    comparison = fetch_resource_comparison(topic, skill_level=skill_level)
    return comparison["qwen_tavily_resources"]


def fetch_resource_comparison(topic: str, skill_level: str = "Beginner") -> Dict[str, Any]:
    """Compatibility adapter for existing pedagogical and frontend callers.

    Runs the deterministic local-first search and the Qwen controller in
    parallel over one shared curriculum index. Neither path touches the web
    unless the curriculum lacks enough relevant matches; both then use DDGS.
    """
    query = (topic or "").strip()
    level = normalize_skill_level(skill_level)
    try:
        agent: Optional[RecommendationAgent] = get_resource_agent()
    except Exception as exc:
        print(f"[ResourceAgent] Recommendation unavailable ({type(exc).__name__})")
        agent = None
    with ThreadPoolExecutor(max_workers=2) as pool:
        local_first = pool.submit(_run_local_first, query, agent)
        qwen = pool.submit(_run_qwen, agent, query, level)
        local_pack, local_s = local_first.result()
        qwen_pack, qwen_s = qwen.result()
    return {
        "tavily_only_resources": local_pack,
        "tavily_only_latency_s": local_s,
        "qwen_tavily_resources": qwen_pack,
        "qwen_tavily_latency_s": qwen_s,
    }
