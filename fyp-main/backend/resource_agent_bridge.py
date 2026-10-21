"""Bridge used only by query_resource_agent. Does not change LangGraph."""

from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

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


def get_resource_agent() -> ResourceAgent:
    global _agent
    if _agent is not None:
        return _agent
    cfg = load_config(AGENT_ROOT / "config" / "config.yaml")
    # OllamaClient is used by the Qwen+Tavily comparison path (ResourceAgent.run).
    _agent = ResourceAgent(
        llm=LlamaCppClient(
            model=cfg.llm.model,
            host=cfg.llm.host,
            temperature=cfg.llm.temperature,
            context_length=cfg.llm.context_length,
            max_tokens=cfg.llm.max_tokens,
            format_json=cfg.llm.format_json,
            request_timeout=cfg.llm.request_timeout,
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


def fetch_resources(topic: str, skill_level: str = "Beginner") -> List[Dict[str, str]]:
    """Legacy single-set helper (Tavily-only). Prefer fetch_resource_comparison()."""
    comparison = fetch_resource_comparison(topic, skill_level=skill_level)
    return comparison["tavily_only_resources"]


def fetch_resource_comparison(topic: str, skill_level: str = "Beginner") -> Dict[str, Any]:
    """Run Tavily-only and Qwen+Tavily in parallel; return both sets and latencies."""
    query = (topic or "").strip() or "automotive electrical"
    if "automotive" not in query.lower() and "vehicle" not in query.lower():
        query = f"automotive vehicle workshop {query}"
    level = normalize_skill_level(skill_level)
    agent = get_resource_agent()

    tavily_pack: List[Dict[str, str]] = []
    qwen_pack: List[Dict[str, str]] = []
    tavily_s: Optional[float] = None
    qwen_s: Optional[float] = None

    def _tavily():
        return agent.search_tavily_only(query, skill_level=level)

    def _qwen():
        return agent.run(query, skill_level=level)

    with ThreadPoolExecutor(max_workers=2) as pool:
        fut_t = pool.submit(_tavily)
        fut_q = pool.submit(_qwen)
        try:
            tres = fut_t.result()
            tavily_pack = package_to_handoff(tres.package.model_dump())
            tavily_s = round(float(tres.total_latency_s), 2)
        except Exception as exc:
            print(f"[ResourceAgent] Tavily-only search failed: {exc}")
        try:
            qres = fut_q.result()
            qwen_pack = package_to_handoff(qres.package.model_dump())
            qwen_s = round(float(qres.total_latency_s), 2)
        except Exception as exc:
            print(f"[ResourceAgent] Qwen+Tavily search failed: {exc}")

    print(
        f"[ResourceAgent] Comparison ready | tavily-only {tavily_s}s ({len(tavily_pack)} items) "
        f"| qwen+tavily {qwen_s}s ({len(qwen_pack)} items)"
    )
    return {
        "tavily_only_resources": tavily_pack,
        "tavily_only_latency_s": tavily_s,
        "qwen_tavily_resources": qwen_pack,
        "qwen_tavily_latency_s": qwen_s,
    }
