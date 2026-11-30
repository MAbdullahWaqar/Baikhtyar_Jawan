"""Select resource links and carry search evidence into the tutor's response."""

from __future__ import annotations

import sys
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from threading import Lock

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

from src.utils.config import load_config
from src.llm.llama_cpp_client import LlamaCppClient
from src.tools.tavily_tool import TavilySearchTool
from src.tools.web_fetcher import WebFetcher
from src.utils.url_utils import is_probably_url
from src.agent.resource_agent import (
    ResourceAgent,
    is_people_profile_or_cv,
    is_shop_or_buy_page,
    normalize_skill_level,
)

_TYPE_MAP = {
    "video": "Video",
    "book": "Curriculum Reference",
    "article": "Article",
}
_TYPE_ORDER = ("Video", "Curriculum Reference", "Article")

_agent: Optional[ResourceAgent] = None
_agent_lock = Lock()


def _build_resource_agent() -> ResourceAgent:
    cfg = load_config(AGENT_ROOT / "config" / "config.yaml")
    return ResourceAgent(
        llm=LlamaCppClient(
            model=cfg.llm.model,
            host=cfg.llm.host,
            temperature=cfg.llm.temperature,
            context_length=cfg.llm.context_length,
            max_tokens=cfg.llm.max_tokens,
            format_json=cfg.llm.format_json,
            request_timeout=int(os.getenv("LLAMA_CPP_TIMEOUT_SECONDS", cfg.llm.request_timeout)),
            api_key=os.getenv("LLAMA_CPP_API_KEY"),
        ),
        tavily_tool=TavilySearchTool(
            api_key=cfg.tavily_api_key,
            max_results=cfg.tavily.max_results,
            search_depth=cfg.tavily.search_depth,
            timeout=cfg.tavily.timeout,
            include_domains=cfg.tavily.include_domains,
            exclude_domains=cfg.tavily.exclude_domains,
        ),
        web_fetcher=WebFetcher(
            max_page_chars=cfg.fetcher.max_page_chars,
            request_timeout=cfg.fetcher.request_timeout,
            max_bytes=cfg.fetcher.max_bytes,
            max_url_length=cfg.fetcher.max_url_length,
            user_agent=cfg.fetcher.user_agent,
            verify_timeout=cfg.fetcher.verify_timeout,
        ),
        config=cfg,
    )


def get_resource_agent() -> ResourceAgent:
    global _agent
    with _agent_lock:
        if _agent is None:
            _agent = _build_resource_agent()
        return _agent


def _to_handoff_item(item: Dict[str, Any]) -> Optional[Dict[str, str]]:
    mapped = _TYPE_MAP.get((item.get("resource_type") or "article").lower(), "Article")
    url = (item.get("url") or "").strip()
    title = (item.get("title") or "").strip()
    if not is_probably_url(url) or not title:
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


def lookup_resources(topic: str, skill_level: str = "Beginner") -> tuple[List[Dict[str, str]], str]:
    query = (topic or "").strip() or "automotive electrical"
    if "automotive" not in query.lower() and "vehicle" not in query.lower():
        query = f"automotive vehicle workshop {query}"
    level = normalize_skill_level(skill_level)
    try:
        agent = get_resource_agent()
        if not agent.tavily.is_configured:
            return [], "unavailable"
        result = agent.run(query, skill_level=level)
    except Exception as exc:
        print(f"[ResourceAgent] search failed ({type(exc).__name__})")
        return [], "unavailable"
    items = package_to_handoff(result.package.model_dump())
    for item in items:
        candidate = result.state.find_candidate(item["url"])
        if candidate:
            excerpt = candidate.fetched_text or candidate.snippet
            if excerpt.strip():
                item["excerpt"] = excerpt.strip()[:650]
    if items:
        return items, "ready"
    return [], "unavailable" if result.status == "FAILED" else "empty"


def fetch_resources(topic: str, skill_level: str = "Beginner") -> List[Dict[str, str]]:
    items, _ = lookup_resources(topic, skill_level=skill_level)
    return items
