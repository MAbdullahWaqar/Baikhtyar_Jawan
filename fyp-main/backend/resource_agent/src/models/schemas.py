"""Pydantic schemas for tool actions and the final resource package.

Also contains robust JSON extraction/recovery for local-model output, since
Qwen3-4B may wrap JSON in prose or code fences despite instructions.
"""

from __future__ import annotations

import json
import re
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

# ---------------------------------------------------------------------------
# Tool action schemas (what the model emits each turn)
# ---------------------------------------------------------------------------

VALID_ACTIONS = {"web_search", "fetch_resource", "final"}


MAX_QUERIES_PER_SEARCH = 3


class WebSearchArgs(BaseModel):
    """A search action. Supports one query (`query`) or several (`queries`).

    Batching multiple queries into a single action lets the agent cover the
    video/article/book categories in ONE model turn (they run in parallel),
    which is the main latency win on local hardware.
    """
    query: str = ""
    queries: list[str] = Field(default_factory=list)
    max_results: int = 5

    @field_validator("max_results")
    @classmethod
    def _bounded(cls, v: int) -> int:
        try:
            v = int(v)
        except (TypeError, ValueError):
            v = 5
        return max(1, min(v, 10))

    @model_validator(mode="after")
    def _normalize_queries(self) -> "WebSearchArgs":
        qs: list[str] = []
        seen = set()
        for q in ([*(self.queries or []), self.query] if self.queries else [self.query, *(self.queries or [])]):
            if isinstance(q, str) and q.strip() and q.strip().lower() not in seen:
                seen.add(q.strip().lower())
                qs.append(q.strip())
        if not qs:
            raise ValueError("web_search needs a non-empty query or queries")
        self.queries = qs[:MAX_QUERIES_PER_SEARCH]
        self.query = self.queries[0]
        return self


class FetchResourceArgs(BaseModel):
    url: str

    @field_validator("url")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("url must be non-empty")
        return v.strip()


# ---------------------------------------------------------------------------
# Final structured output schemas
# ---------------------------------------------------------------------------


def _clamp_score(v: Any) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return 0.0
    # Accept 0-10 scale from the model and rescale to 0-1.
    if f > 1.0:
        f = f / 10.0 if f <= 10.0 else 1.0
    return max(0.0, min(1.0, f))


class ResourceItem(BaseModel):
    rank: int = 0
    title: str = ""
    url: str
    source: str = ""
    resource_type: str = "other"
    relevance_score: float = 0.0
    authority_score: float = 0.0
    educational_value_score: float = 0.0
    overall_score: float = 0.0
    reason: str = ""
    view_count: int | None = None  # YouTube views when known; omitted for other types

    @field_validator(
        "relevance_score",
        "authority_score",
        "educational_value_score",
        "overall_score",
        mode="before",
    )
    @classmethod
    def _scores(cls, v: Any) -> float:
        return _clamp_score(v)

    @field_validator("url")
    @classmethod
    def _url_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("resource url must be non-empty")
        return v.strip()


class RejectedResource(BaseModel):
    url: str = ""
    title: str = ""
    reason: str = ""


class ResourcePackage(BaseModel):
    student_query: str
    skill_level: str = ""
    search_required: bool = True
    search_queries: list[str] = Field(default_factory=list)
    resources: list[ResourceItem] = Field(default_factory=list)
    rejected_resources: list[RejectedResource] = Field(default_factory=list)

    def top(self, n: int | None = None) -> list[ResourceItem]:
        ordered = sorted(self.resources, key=lambda r: (r.rank if r.rank else 999, -r.overall_score))
        return ordered[:n] if n else ordered


# ---------------------------------------------------------------------------
# Robust JSON extraction / recovery
# ---------------------------------------------------------------------------


def _strip_code_fences(text: str) -> str:
    t = text.strip()
    t = re.sub(r"^```(?:json)?", "", t, flags=re.IGNORECASE).strip()
    t = re.sub(r"```$", "", t).strip()
    return t


def _iter_balanced_objects(text: str):
    """Yield substrings that are balanced {...} objects, respecting strings."""
    depth = 0
    start = -1
    in_str = False
    esc = False
    for i, ch in enumerate(text):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            if depth > 0:
                depth -= 1
                if depth == 0 and start >= 0:
                    yield text[start : i + 1]
                    start = -1


def _light_repair(fragment: str) -> str:
    s = fragment.replace("\u201c", '"').replace("\u201d", '"').replace("\u2019", "'")
    s = re.sub(r",\s*}", "}", s)
    s = re.sub(r",\s*]", "]", s)
    if s.count("{") > s.count("}"):
        s += "}" * (s.count("{") - s.count("}"))
    if s.count("[") > s.count("]"):
        s += "]" * (s.count("[") - s.count("]"))
    return s


def extract_json_objects(text: str) -> list[dict]:
    """Return all parseable JSON objects found in text (best effort)."""
    if not text:
        return []
    found: list[dict] = []
    cleaned = _strip_code_fences(text)

    # Try the whole thing first.
    for candidate in (cleaned, text):
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return [obj]
        except json.JSONDecodeError:
            pass

    for frag in _iter_balanced_objects(text):
        for attempt in (frag, _light_repair(frag)):
            try:
                obj = json.loads(attempt)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                found.append(obj)
                break
    return found


def _iter_all_balanced_objects(text: str):
    """Yield every balanced {...} object at ANY nesting depth.

    Unlike _iter_balanced_objects (top level only), this uses a stack so it can
    recover the individual resource objects nested inside a *truncated* final
    package whose outer braces never close.
    """
    stack: list[int] = []
    in_str = False
    esc = False
    for i, ch in enumerate(text):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            stack.append(i)
        elif ch == "}":
            if stack:
                start = stack.pop()
                yield text[start : i + 1]


_RESOURCE_META_KEYS = (
    "title", "rank", "resource_type", "relevance_score",
    "authority_score", "educational_value_score", "overall_score",
)


def recover_resource_items(text: str) -> list[dict]:
    """Best-effort: pull resource-like dicts out of a truncated final reply.

    Used when the whole final JSON fails to parse (e.g. it was cut off by the
    token limit). Keeps the model's own evaluation instead of discarding it.
    """
    items: list[dict] = []
    seen: set[str] = set()
    for frag in _iter_all_balanced_objects(text):
        obj = None
        for attempt in (frag, _light_repair(frag)):
            try:
                loaded = json.loads(attempt)
            except json.JSONDecodeError:
                continue
            if isinstance(loaded, dict):
                obj = loaded
                break
        if obj is None:
            continue
        url = str(obj.get("url", "")).strip()
        if not url:
            continue
        # Must look like a resource (not a rejected stub or the action wrapper).
        if not any(k in obj for k in _RESOURCE_META_KEYS):
            continue
        key = url.lower()
        if key in seen:
            continue
        seen.add(key)
        items.append(obj)
    return items


class ParsedAction(BaseModel):
    action: Literal["web_search", "fetch_resource", "final"]
    web_search: Optional[WebSearchArgs] = None
    fetch_resource: Optional[FetchResourceArgs] = None
    final: Optional[ResourcePackage] = None
    raw: dict = Field(default_factory=dict)


def _coerce_final(obj: dict, student_query: str) -> Optional[ResourcePackage]:
    """Accept {"action":"final","result":{...}} or a bare package-like object."""
    result = obj.get("result") if isinstance(obj.get("result"), dict) else None
    if result is None and ("resources" in obj or "search_required" in obj):
        result = obj
    if result is None:
        return None
    result = dict(result)
    result.setdefault("student_query", student_query)
    # Drop resources without a usable url instead of failing the whole parse.
    if isinstance(result.get("resources"), list):
        result["resources"] = [
            r for r in result["resources"] if isinstance(r, dict) and str(r.get("url", "")).strip()
        ]
    try:
        return ResourcePackage(**result)
    except ValidationError:
        return None


def parse_action(text: str, student_query: str = "") -> tuple[Optional[ParsedAction], Optional[str]]:
    """Parse model output into a validated action.

    Returns (action, error). Exactly one is non-None.
    Unknown actions are rejected (safety: only registered tools may run).
    """
    objects = extract_json_objects(text)
    if not objects:
        return None, "no_json_object_found"

    # Prefer an explicit final; otherwise take the first valid tool action.
    fallback_error = "no_valid_action"
    tool_hit: Optional[ParsedAction] = None

    for obj in objects:
        action = str(obj.get("action", "")).strip().lower()

        # Bare package (no explicit action) counts as final.
        if not action and ("resources" in obj or "search_required" in obj):
            pkg = _coerce_final(obj, student_query)
            if pkg is not None:
                return ParsedAction(action="final", final=pkg, raw=obj), None

        if action == "final":
            pkg = _coerce_final(obj, student_query)
            if pkg is not None:
                return ParsedAction(action="final", final=pkg, raw=obj), None
            fallback_error = "final_action_invalid_schema"
            continue

        if action == "web_search" and tool_hit is None:
            args = obj.get("arguments", obj)
            try:
                ws = WebSearchArgs(**{k: args.get(k) for k in ("query", "queries", "max_results") if k in args})
                tool_hit = ParsedAction(action="web_search", web_search=ws, raw=obj)
            except ValidationError as exc:
                fallback_error = f"web_search_args_invalid: {exc.errors()[:1]}"

        elif action == "fetch_resource" and tool_hit is None:
            args = obj.get("arguments", obj)
            try:
                fr = FetchResourceArgs(**{k: args.get(k) for k in ("url",) if k in args})
                tool_hit = ParsedAction(action="fetch_resource", fetch_resource=fr, raw=obj)
            except ValidationError as exc:
                fallback_error = f"fetch_resource_args_invalid: {exc.errors()[:1]}"

        elif action and action not in VALID_ACTIONS:
            fallback_error = f"unknown_action: {action}"

    if tool_hit is not None:
        return tool_hit, None
    return None, fallback_error
