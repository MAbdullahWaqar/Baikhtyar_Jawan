"""Compatibility facade for the local-first Qwen recommendation controller.

Public run/search delegate to RecommendationAgent. The explicit Tavily-only
comparison method and legacy web helpers remain available for existing callers.
The local-first controller never executes model-generated code or URLs.
"""

from __future__ import annotations

import json
import re
import time
from threading import Lock
from dataclasses import dataclass, field
from typing import Any

from ..llm.llama_cpp_client import LLMResponse, LlamaCppClient, LlamaCppError
from ..models.schemas import (
    ParsedAction,
    RejectedResource,
    ResourceItem,
    ResourcePackage,
    parse_action,
    recover_resource_items,
)
from ..tools.tavily_tool import TavilySearchTool
from ..tools.web_fetcher import WebFetcher, is_lenient_media_url
from ..utils.url_utils import normalize_url
from ..utils.youtube_views import format_views, is_youtube_url, parse_view_count
from .state import AgentState, Candidate, StepRecord


# Format categories we try to balance in every result.
CATEGORY_ORDER = ("video", "article", "book")

VALID_SKILL_LEVELS = ("beginner", "intermediate", "advanced")

# Query hints shown to the model in the first turn.
_LEVEL_QUERY_HINTS = {
    "beginner": 'e.g. add "for beginners", "introduction", "basics", or "explained simply"',
    "intermediate": 'e.g. add "intermediate", "practical guide", or "with examples"',
    "advanced": (
        'Do NOT search "what is X" or generic physics/chemistry. '
        'Search like an experienced automotive technician: '
        '"X automotive technician diagnosis YouTube", '
        '"X automotive workshop SAE BTEC"'
    ),
}

# Cue words that indicate a beginner/intermediate query already targets the level.
_LEVEL_TERMS = {
    "beginner": ("beginner", "beginners", "introduction", "intro ", "intro to",
                 "basics", "basic ", "explained simply", "for dummies",
                 "getting started", "fundamentals", "easy"),
    "intermediate": ("intermediate", "practical", "hands-on", "hands on",
                     "with examples", "how to", "applied"),
}
_LEVEL_APPEND = {
    "beginner": "for beginners introduction basics",
    "intermediate": "intermediate practical guide with examples",
}

# Soft wrappers that make a search look like a beginner explainer even when
# the student asked for advanced material. Stripped before we rebuild.
_ADVANCED_NOISE = re.compile(
    r"\b("
    r"what is|what are|what's|whats|explain(?:ed)?(?: simply)?|"
    r"tell me about|introduction to|intro to|introducing|"
    r"basics? of|for beginners?|for intermediate(?: learners)?|"
    r"for advanced(?: learners)?|in-?depth|rigorous|"
    r"explained for \w+|graduate-?level|graduate notes|graduate|"
    r"mit ocw|university course|lecture notes theory"
    r")\b",
    re.IGNORECASE,
)
_FORMAT_WORDS = re.compile(
    r"\b(youtube|videos?|watch|lectures?|books?|textbooks?|monographs?)\b",
    re.IGNORECASE,
)


def _core_topic(query: str) -> str:
    """Strip question/explainer wrappers so the subject remains."""
    q = _ADVANCED_NOISE.sub(" ", query)
    q = re.sub(r"\s+", " ", q).strip(" ?.,;:")
    return q or query.strip()


# Keep Tavily inside this product's domain (auto electrician / workshop).
_AUTOMOTIVE_ANCHORS = (
    "automotive", "automobile", "vehicle", "workshop", "mechanic",
    "clutch", "transmission", "gearbox", "drivetrain", "engine",
)
_ROMAN_URDU_STOP = {
    "mein", "mai", "me", "kya", "kia", "hai", "hain", "hota", "hoti", "hote",
    "har", "ka", "ki", "ke", "se", "ko", "aur", "lekin", "magar",
    "nahi", "nahin", "nae", "kaise", "kese", "karein", "karen", "karo",
    "karta", "karti", "karte", "karna", "karne",
    "yeh", "ye", "woh", "wo", "wala", "wali", "wale", "hy",
    "tha", "thi", "toh", "bhi", "hi", "sirf", "kyun", "kyu",
    "kahan", "kidhar", "kitna", "kitni", "apka", "apki", "hum", "ham",
    "iss", "us", "un", "aik",
}
_FOCUS_TERMS = (
    "clutch", "transmission", "gearbox", "drivetrain", "driveline",
    "engine", "rpm", "alternator", "starter", "battery", "torque",
    "flywheel", "overheat", "voltage", "multimeter", "ignition",
    "brake", "suspension", "sensor", "ecu", "fuel", "injector",
    "slipping", "slip", "crank",
)
# Abstract science Tavily returns when queries say "energy" + MIT OCW / graduate.
_OFF_DOMAIN_MARKERS = (
    "groundwater", "hydrology", "chemical kinetics", "reaction kinetics",
    "organic chemistry", "quantum mechanic", "navier-stokes",
    "computational fluid dynamics", "stoichiometry", "molecular dynamic",
    "atmospheric chemistry", "climate change", "plasma physic",
    "statistical mechanic", "quantum chemistry", "biochemistry",
    "fluid mechanics", "fluid dynamics", "chemical reaction",
    "reaction rate theory", "continuum mechanic",
)
_KEEP_IF_AUTOMOTIVE = (
    "clutch", "transmission", "gearbox", "drivetrain", "torque converter",
    "automotive", "automobile", "vehicle", "car engine", "workshop",
    "manual transmission", "automatic transmission", "flywheel",
)


def _has_word(text: str, word: str) -> bool:
    return bool(re.search(rf"\b{re.escape(word)}\b", text, re.IGNORECASE))


def _anchor_automotive(query: str) -> str:
    """Every Tavily query must stay on cars / workshop diagnosis."""
    q = (query or "").strip()
    if not q:
        return q
    if any(_has_word(q, w) for w in _AUTOMOTIVE_ANCHORS):
        return q
    return f"automotive vehicle {q}"


def _inject_student_focus(query: str, student_query: str) -> str:
    """Keep clutch/RPM/engine terms from the student question in every search."""
    found = [t for t in _FOCUS_TERMS if _has_word(student_query, t)]
    if not found:
        return query
    missing = [t for t in found if t not in query.lower()]
    if not missing:
        return query
    return f"{query} {' '.join(missing[:4])}".strip()


def _deemphasize_abstract_energy(query: str) -> str:
    """Bare 'energy loss' retrieves physics/chemistry. Pair it with drivetrain."""
    if not _has_word(query, "energy"):
        return query
    if any(_has_word(query, w) for w in ("clutch", "transmission", "gearbox", "drivetrain", "engine", "rpm")):
        return query
    return f"automotive clutch transmission {query}"


def _rewrite_advanced_query(query: str) -> str:
    """Target experienced technicians, not generic graduate physics/chemistry.

    MIT OCW + 'energy loss' previously returned groundwater hydrology,
    fluid dynamics, and chemical kinetics — off-domain for this tutor.
    """
    original = query.lower()
    core = _core_topic(query)
    topic = _FORMAT_WORDS.sub(" ", core)
    topic = re.sub(r"\s+", " ", topic).strip() or core
    topic = _anchor_automotive(topic)
    if any(w in original for w in ("youtube", "video", "watch", "lecture")):
        return f"{topic} automotive technician advanced diagnosis YouTube"
    if any(w in original for w in ("book", "textbook", "monograph")):
        return f"{topic} automotive workshop manual SAE BTEC free PDF"
    return f"{topic} automotive technician advanced diagnosis"


def apply_skill_level_to_query(query: str, level: str) -> str:
    """Force every search to target the student's level.

    Beginner/intermediate: append a cue if the model forgot one.
    Advanced: rewrite to technician-level automotive material — not
    generic MIT OCW / graduate physics pages.
    """
    q = (query or "").strip()
    if not q:
        return q
    if level == "advanced":
        return _rewrite_advanced_query(q)
    ql = q.lower()
    terms = _LEVEL_TERMS.get(level, ())
    if any(t in ql for t in terms):
        return q
    suffix = _LEVEL_APPEND.get(level, "")
    return f"{q} {suffix}".strip() if suffix else q


def formulate_tavily_query(query: str, student_query: str, level: str) -> str:
    """Final Tavily string: level cue + automotive domain + student focus words."""
    q = apply_skill_level_to_query(query, level)
    q = _anchor_automotive(q)
    q = _inject_student_focus(q, student_query)
    q = _deemphasize_abstract_energy(q)
    return re.sub(r"\s+", " ", q).strip()


def is_off_domain_academic(url: str, title: str = "", snippet: str = "") -> bool:
    """Drop chemistry/fluids/hydrology pages that are not about the vehicle."""
    blob = f"{url} {title} {snippet}".lower()
    if any(ok in blob for ok in _KEEP_IF_AUTOMOTIVE):
        return False
    return any(m in blob for m in _OFF_DOMAIN_MARKERS)


_UNOPENABLE_FETCH_MARKERS = (
    "access_denied_page",
    "blocked_or_paywall",
    "http_401",
    "http_403",
    "http_404",
    "http_410",
    "http_451",
)


def _is_unopenable_fetch_error(error: str | None) -> bool:
    err = (error or "").lower()
    return any(marker in err for marker in _UNOPENABLE_FETCH_MARKERS)


def normalize_skill_level(value: str) -> str:
    """Map user input to one of beginner/intermediate/advanced (default beginner)."""
    v = (value or "").strip().lower()
    if v in ("b", "beg", "beginner", "basic", "novice", "1"):
        return "beginner"
    if v in ("i", "int", "intermediate", "medium", "2"):
        return "intermediate"
    if v in ("a", "adv", "advanced", "expert", "hard", "3"):
        return "advanced"
    return "beginner"

_VIDEO_MARKERS = ("youtube.com", "youtu.be", "vimeo.com", "video")
# Freely readable references only — never storefronts.
_BOOK_MARKERS = (
    "books.google", "google.com/books", "openlibrary.org",
    "archive.org/details", "ocw.mit.edu", ".pdf",
)
_SHOP_HOST_MARKERS = (
    "amazon.", "amzn.", "amzn.to",
    "ebay.", "walmart.",
    "goodreads.com",
    "barnesandnoble.", "abebooks.", "alibris.",
    "bookshop.org", "thriftbooks.", "betterworldbooks.",
    "play.google.com/store", "play.google.com/books",
    "oreilly.com", "mheducation.", "pearson.",
)
_BUY_TITLE_MARKERS = (
    "buy now", "add to cart", "for sale",
    "textbook recommendation", "book recommendation",
    "books to buy", "where to buy", "best books",
    "order the book", "purchase the book",
)
# CVs, job profiles, and faculty bios are not lesson material.
_PROFILE_HOST_MARKERS = (
    "linkedin.com", "linkedin.com/in/",
    "indeed.com", "glassdoor.com", "naukri.com",
    "bayt.com", "ziprecruiter.", "monster.com",
    "rozee.pk", "mustakbil.com",
    "people.engineering.", "people.cs.", "people.ece.",
    "researchgate.net/profile", "academia.edu",
)
_PROFILE_TITLE_MARKERS = (
    "curriculum vitae", "curriculum vita", "cv of ",
    "resume of", "résumé", "resume -", " - resume",
    "biodata", "faculty profile", "staff profile",
    "linkedin", "view my profile",
)
_PROFILE_URL_MARKERS = (
    "/curriculum-vitae", "/curriculum_vitae", "/cv.pdf",
    "/vitae", "/resume.pdf", "/resume/", "/cv/",
)


# Heuristic markers to detect a resource's level from its URL/title. Used only
# as a safety net when the agent auto-fills or replaces a resource, so it never
# substitutes a basic item for an advanced learner (or vice versa).
_BASIC_MARKERS = (
    "basics", "basic ", "for beginners", "beginner", "introduction to",
    "intro to", "explained simply", "for dummies", "middle school",
    "high school", "gcse", "ks2", "ks3", "for kids", "eli5", "made easy",
    "crash course", "simplified", "in 5 minutes", "in 10 minutes", "made simple",
)
_ADVANCED_MARKERS = (
    "advanced", "graduate", "graduate-level", "phd", "rigorous", "derivation",
    "in-depth", "in depth", "deep dive", "research paper", "lecture notes",
)


# Titles/snippets that are people *asking* for resources, not resources themselves.
# "Looking for a good beginners book..." on Reddit is a request, not a textbook.
_HELP_SEEKING_MARKERS = (
    "looking for",
    "look for a",
    "can anyone recommend",
    "can someone recommend",
    "can you recommend",
    "please recommend",
    "recommend me",
    "recommend a book",
    "any recommendations",
    "any suggestion",
    "any suggestions",
    "where can i find",
    "where can i get",
    "where to find",
    "where to get",
    "help me find",
    "help me choose",
    "need a book",
    "need a textbook",
    "need a recommendation",
    "need recommendations",
    "what book should",
    "which book should",
    "suggest a book",
    "suggest me",
    "does anyone have",
    "does anyone know",
    "does anyone recommend",
    "i need a book",
    "searching for a book",
    "searching for a textbook",
    "book recommendations?",
    "resource recommendations?",
)


def is_help_seeking(url: str, title: str, snippet: str = "") -> bool:
    """True if this page is someone asking for resources, not a resource itself."""
    text = f"{title} {snippet}".lower()
    if not text.strip():
        return False
    return any(m in text for m in _HELP_SEEKING_MARKERS)


def is_shop_or_buy_page(url: str, title: str = "", snippet: str = "") -> bool:
    """True if this is a storefront / 'buy this book' page, not free learning material."""
    blob = f"{url} {title} {snippet}".lower()
    if any(m in blob for m in _SHOP_HOST_MARKERS):
        return True
    return any(m in f"{title} {snippet}".lower() for m in _BUY_TITLE_MARKERS)


def is_people_profile_or_cv(url: str, title: str = "", snippet: str = "") -> bool:
    """True if this is a CV, resume, LinkedIn, or job-profile page — not a lesson."""
    u = (url or "").lower()
    text = f"{title} {snippet}".lower()
    blob = f"{u} {text}"
    if any(m in blob for m in _PROFILE_HOST_MARKERS):
        return True
    if any(m in u for m in _PROFILE_URL_MARKERS):
        return True
    return any(m in text for m in _PROFILE_TITLE_MARKERS)


def is_wrong_level(url: str, title: str, level: str) -> bool:
    """True if a candidate's title/URL clearly signals the wrong level."""
    text = f"{url} {title}".lower()
    if level == "advanced":
        return any(m in text for m in _BASIC_MARKERS)
    if level == "beginner":
        return any(m in text for m in _ADVANCED_MARKERS)
    return False


def classify_category(url: str, title: str = "", declared: str = "") -> str:
    """Map a resource to one of: video, book, article (based on real URL/type).

    Uses only the retrieved URL, its title, and the model's declared type — never
    fabricates. Order matters: video first, then book, else article.
    """
    u = (url or "").lower()
    t = (title or "").lower()
    d = (declared or "").lower().strip()
    if is_shop_or_buy_page(url, title):
        return "shop"
    if is_people_profile_or_cv(url, title):
        return "profile"
    if d == "video" or any(m in u for m in _VIDEO_MARKERS):
        return "video"
    if d == "book" or any(m in u for m in _BOOK_MARKERS):
        return "book"
    return "article"


@dataclass
class AgentResult:
    package: ResourcePackage
    state: AgentState
    status: str  # SUCCESS | PARTIAL | FAILED
    error: str | None = None
    total_latency_s: float = 0.0
    trajectory: list[dict[str, Any]] = field(default_factory=list)

    def to_log_record(self) -> dict[str, Any]:
        return {
            "student_query": self.state.student_query,
            "status": self.status,
            "error": self.error,
            "total_latency_s": round(self.total_latency_s, 3),
            "metrics": self.state.metrics(),
            "search_queries": self.state.search_queries,
            "fetched_urls": self.state.fetched_urls,
            "trajectory": self.trajectory,
            "final_package": self.package.model_dump() if self.package else None,
        }


class ResourceAgent:
    def __init__(
        self,
        llm: LlamaCppClient,
        tavily_tool: TavilySearchTool,
        web_fetcher: WebFetcher,
        config,
        logger=None,
        recommendation_agent=None,
    ):
        self.llm = llm
        self.tavily = tavily_tool
        self.fetcher = web_fetcher
        self.config = config
        self.logger = logger
        self._recommendation_agent = recommendation_agent
        self._recommendation_lock = Lock()
        self.system_prompt = config.load_system_prompt()

        self.verify_links = getattr(config.fetcher, "verify_links", True)
        self.min_youtube_views = int(getattr(config.fetcher, "min_youtube_views", 5_000) or 0)
        self.max_search = config.agent.max_search_calls
        self.max_fetch = config.agent.max_fetch_calls
        self.max_steps = config.agent.max_agent_steps
        self.debug = config.debug

        # Per-step token budgets: decision steps only need a short JSON action,
        # so cap them low; the final package gets the full budget.
        self.final_max_tokens = config.llm.max_tokens
        self.decision_max_tokens = min(384, config.llm.max_tokens)
        # How much fetched page text to surface to the model on the next turn.
        self.fetch_observation_chars = 1800

    # -- logging helpers ---------------------------------------------------

    def _say(self, message: str) -> None:
        if self.logger:
            self.logger.info(message)
        else:
            print(message)

    def _debug(self, message: str) -> None:
        if self.debug:
            self._say(message)

    # -- public API --------------------------------------------------------

    def search(self, student_query: str, skill_level: str = "beginner") -> dict[str, Any]:
        """Convenience API for the Tutor Agent. Returns a plain dict package."""
        result = self.run(student_query, skill_level=skill_level)
        return result.package.model_dump()

    def search_tavily_only(self, student_query: str, skill_level: str = "beginner") -> AgentResult:
        """Tavily + Python ranking: one video, one article, one free book/PDF.

        No Qwen / no fetch_resource tool loop. Filters (views, shops, CVs,
        off-domain, unopenable links) still apply.
        """
        run_start = time.perf_counter()
        skill_level = normalize_skill_level(skill_level)
        state = AgentState(student_query=student_query.strip(), skill_level=skill_level)

        self._say("[ResourceAgent] Mode: tavily-only (Qwen controller skipped)")
        self._say("[Agent] Search required: YES")
        self._say(f"[Agent] Skill level: {skill_level}")

        queries = self._tavily_only_queries(student_query, skill_level)
        video_q, article_q, book_q = queries
        self._say(f"[Agent] Query: {video_q}  [include youtube.com]")
        self._say(f"[Agent] Query: {article_q}")
        self._say(f"[Agent] Query: {book_q}")
        self._say("[Tavily] Searching (3 queries, parallel)...")
        responses, query_list = self._tavily_format_search(video_q, article_q, book_q)
        state.tavily_latency_s = max((r.latency_s for r in responses), default=0.0)

        total_hits = 0
        total_new = 0
        errors: list[str] = []
        for q, resp in zip(query_list, responses):
            if resp.error:
                errors.append(resp.error)
                continue
            state.search_calls += 1
            state.search_queries.append(q)
            total_hits += len(resp.results)
            total_new += state.add_candidates(resp.results, q)

        if total_hits == 0:
            fallback = self._english_search_topic(student_query) or "four stroke engine cycle"
            self._say(
                f"[Tavily] No results ({errors[0] if errors else 'empty'}). "
                f"Retrying with English topic: {fallback}"
            )
            video_q = f"{fallback} YouTube"
            article_q = f"{fallback} explained article tutorial"
            book_q = f"{fallback} free PDF lecture notes"
            self._say(f"[Agent] Query: {video_q}  [include youtube.com]")
            self._say(f"[Agent] Query: {article_q}")
            self._say(f"[Agent] Query: {book_q}")
            responses, query_list = self._tavily_format_search(video_q, article_q, book_q)
            state.tavily_latency_s += max((r.latency_s for r in responses), default=0.0)
            errors = []
            for q, resp in zip(query_list, responses):
                if resp.error:
                    errors.append(resp.error)
                    continue
                state.search_calls += 1
                state.search_queries.append(q)
                total_hits += len(resp.results)
                total_new += state.add_candidates(resp.results, q)

        if total_hits == 0:
            msg = errors[0] if errors else "no results"
            self._say(f"[Tavily] No results ({msg}).")
            pkg = ResourcePackage(
                student_query=state.student_query,
                skill_level=skill_level,
                search_required=True,
                search_queries=list(state.search_queries),
                resources=[],
                rejected_resources=[],
            )
            total = time.perf_counter() - run_start
            self._say(
                f"[ResourceAgent] Tavily-only generated in {total:.1f}s "
                f"(tavily {state.tavily_latency_s:.1f}s, 0 items)"
            )
            return AgentResult(
                package=pkg, state=state, status="FAILED", error=msg,
                total_latency_s=total,
            )

        self._say(f"[Tavily] Retrieved {total_hits} candidates ({total_new} new).")
        mix = self._category_counts(state.candidates)
        self._say(f"[Tavily] Mix before filters: {mix}")
        self._drop_low_view_videos(state)
        self._drop_help_seeking(state)
        self._drop_shop_pages(state)
        self._drop_people_profiles(state)
        self._drop_off_domain(state)
        self._drop_unopenable_articles(state)
        self._say(f"[Tavily] Mix after filters: {self._category_counts(state.candidates)}")
        self._say("[Agent] Ranking resources (Tavily score, one per type)...")

        items = [
            ResourceItem(
                title=c.title,
                url=c.url,
                source=c.source,
                resource_type=classify_category(c.url, c.title),
                relevance_score=round(min(1.0, c.tavily_score), 3),
                authority_score=0.0,
                educational_value_score=0.0,
                overall_score=round(min(1.0, c.tavily_score), 3),
                view_count=c.view_count,
                reason="Top Tavily result for this format (video / article / book).",
            )
            for c in state.candidates
            if classify_category(c.url, c.title) in CATEGORY_ORDER
            and not is_people_profile_or_cv(c.url, c.title, c.snippet)
            and not is_shop_or_buy_page(c.url, c.title, c.snippet)
            and not is_help_seeking(c.url, c.title, c.snippet)
            and not is_off_domain_academic(c.url, c.title, c.snippet)
        ]
        rejected: list[RejectedResource] = []
        mixed = self._balance_order(items, limit=3)
        resources = self._ensure_reachable(mixed, state, rejected)
        # Guarantee at most one of each type in the final three.
        resources = self._one_per_category(resources)

        pkg = ResourcePackage(
            student_query=state.student_query,
            skill_level=skill_level,
            search_required=True,
            search_queries=list(state.search_queries),
            resources=resources,
            rejected_resources=rejected,
        )
        self._say("[Agent] Completed.")
        total = time.perf_counter() - run_start
        types = ", ".join(r.resource_type for r in resources) or "none"
        self._say(
            f"[ResourceAgent] Tavily-only generated in {total:.1f}s "
            f"(tavily {state.tavily_latency_s:.1f}s, {len(resources)} items: {types})"
        )
        return AgentResult(
            package=pkg, state=state, status="SUCCESS", error=None,
            total_latency_s=total,
        )

    def _tavily_format_search(self, video_q: str, article_q: str, book_q: str):
        """Parallel Tavily: YouTube-restricted video query + open article/book queries."""
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
            fut_v = ex.submit(
                self.tavily.search,
                video_q,
                self.tavily.max_results,
                ["youtube.com", "www.youtube.com", "youtu.be"],
            )
            fut_a = ex.submit(self.tavily.search, article_q, self.tavily.max_results)
            fut_b = ex.submit(self.tavily.search, book_q, self.tavily.max_results)
            responses = [fut_v.result(), fut_a.result(), fut_b.result()]
        return responses, [video_q, article_q, book_q]

    def _tavily_only_queries(self, student_query: str, skill_level: str) -> list[str]:
        """Three format-targeted English searches (Roman Urdu particles stripped)."""
        short = self._english_search_topic(student_query)
        return [
            f"{short} YouTube",
            formulate_tavily_query(f"{short} article tutorial explained", short, skill_level),
            formulate_tavily_query(f"{short} free PDF lecture notes workshop manual", short, skill_level),
        ]

    @staticmethod
    def _english_search_topic(student_query: str) -> str:
        """Keep English/technical tokens; drop Roman Urdu filler (mein, kya, hota, hai).

        'Engine mein 4-stroke cycle kya hota hai?' → 'Engine 4-stroke cycle'
        """
        tokens = re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", student_query or "")
        kept: list[str] = []
        seen = set()
        for tok in tokens:
            low = tok.lower()
            if low in _ROMAN_URDU_STOP or low in {
                "automotive", "vehicle", "workshop", "diagnostic",
                "troubleshooting", "how", "to", "diagnose",
            }:
                continue
            if len(low) < 2:
                continue
            if low in seen:
                continue
            seen.add(low)
            kept.append(tok)
        topic = " ".join(kept).strip()
        if len(topic) < 6:
            return "four stroke engine cycle automotive"
        return topic[:90]

    @staticmethod
    def _compact_search_topic(student_query: str) -> str:
        """Drop boilerplate prefixes so Tavily can match YouTube titles."""
        return ResourceAgent._english_search_topic(student_query)

    @staticmethod
    def _category_counts(candidates) -> str:
        counts = {"video": 0, "article": 0, "book": 0, "other": 0}
        for c in candidates:
            cat = classify_category(c.url, c.title)
            counts[cat if cat in counts else "other"] += 1
        return (
            f"video={counts['video']} article={counts['article']} "
            f"book={counts['book']} other={counts['other']}"
        )

    @staticmethod
    def _one_per_category(items: list[ResourceItem]) -> list[ResourceItem]:
        """Keep the best video, article, and book — never three of the same type."""
        chosen: dict[str, ResourceItem] = {}
        for it in items:
            cat = classify_category(it.url, it.title, it.resource_type)
            if cat not in CATEGORY_ORDER:
                continue
            if cat not in chosen:
                chosen[cat] = it
        out = [chosen[c] for c in CATEGORY_ORDER if c in chosen]
        for i, it in enumerate(out, start=1):
            it.rank = i
        return out

    def _drop_unopenable_articles(self, state: AgentState) -> int:
        """Drop article candidates a student cannot open (Access Denied / 403)."""
        if not self.verify_links:
            return 0
        articles = [
            c for c in state.candidates
            if classify_category(c.url, c.title) == "article"
            and not is_lenient_media_url(c.url)
        ]
        if not articles:
            return 0
        checks = self._check_urls([c.url for c in articles[:8]])
        kept = []
        dropped = 0
        article_urls = {c.url for c in articles}
        for c in state.candidates:
            if c.url in article_urls and not checks.get(c.url, (True, ""))[0]:
                dropped += 1
                self._debug(
                    f"[Agent] Dropping unopenable article ({checks.get(c.url, (False, ''))[1]}): {c.url}"
                )
                continue
            kept.append(c)
        state.candidates = kept
        if dropped:
            self._say(f"[Agent] Dropped {dropped} article(s) that cannot be opened.")
        return dropped

    def run(self, student_query: str, skill_level: str = "beginner") -> AgentResult:
        """Local-first Qwen agent; preserves the bridge's AgentResult contract."""
        from .recommendation_agent import RecommendationAgent

        with self._recommendation_lock:
            if self._recommendation_agent is None:
                # Qwen has component-local settings, independent of the shared
                # llama.cpp client still used by legacy comparison code.
                self._recommendation_agent = RecommendationAgent(tavily=self.tavily)
        result = self._recommendation_agent.run(student_query, normalize_skill_level(skill_level))
        return AgentResult(package=result.package, state=result.state, status=result.status,
                           error=result.error, total_latency_s=result.total_latency_s,
                           trajectory=result.trajectory)

    def _run_legacy_web_controller(self, student_query: str, skill_level: str = "beginner") -> AgentResult:
        """Qwen JSON-controller loop (search / fetch / rank).

        Retained legacy web-only implementation. Public run/search use the
        local-first RecommendationAgent instead.
        """
        run_start = time.perf_counter()
        skill_level = normalize_skill_level(skill_level)
        state = AgentState(student_query=student_query.strip(), skill_level=skill_level)
        trajectory: list[dict[str, Any]] = []

        # Bounded-prompt design: instead of accumulating every tool result (which
        # makes each step re-process an ever-growing prompt and is the main cause
        # of slow runs on an 8 GB M2), we rebuild a compact prompt each turn from
        # a running observation + a summarized state view.
        base_messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": self._initial_user_message(student_query, skill_level)},
        ]
        observation = "No tools have been used yet. Decide your first action."

        self._say("[Agent] Analyzing request...")

        final_pkg: ResourcePackage | None = None
        status = "FAILED"
        error: str | None = None
        # Raw text of the last reply that looked like a (possibly truncated) final,
        # so we can recover the model's evaluation if the JSON didn't fully parse.
        last_final_attempt: str | None = None

        for step in range(1, self.max_steps + 1):
            state.step_count = step
            budget = state.budget_view(self.max_search, self.max_fetch, self.max_steps)
            force_final = (
                step == self.max_steps
                or (budget["searches_remaining"] == 0 and budget["fetches_remaining"] == 0
                    and state.search_calls > 0)
            )

            messages = base_messages + [
                {"role": "user", "content": self._turn_message(state, observation, force_final)}
            ]
            step_tokens = self.final_max_tokens if force_final else self.decision_max_tokens

            self._debug(f"[Agent] Step {step}: thinking (force_final={force_final})...")
            try:
                resp: LLMResponse = self.llm.chat(messages, max_tokens=step_tokens)
            except LlamaCppError as exc:
                error = f"LLM error: {exc}"
                self._say(f"[Agent] {error}")
                break

            state.llm_calls += 1
            state.llm_latency_s += resp.latency_s

            # Remember any reply that tried to produce a final package, so a
            # truncated one can still be recovered instead of falling back to Tavily.
            if force_final or '"resources"' in resp.content or '"final"' in resp.content:
                last_final_attempt = resp.content

            action, parse_err = parse_action(resp.content, student_query=student_query)
            record = StepRecord(
                step=step,
                llm_latency_s=resp.latency_s,
                raw_output=resp.content,
                parse_error=parse_err,
            )

            if action is None:
                record.action = "parse_error"
                record.note = parse_err or "unparseable"
                state.steps.append(record)
                trajectory.append(self._traj(record))
                self._debug(f"[Agent] Step {step}: could not parse action ({parse_err}).")
                observation = (
                    f"Your previous reply was not a valid single JSON action ({parse_err}). "
                    "Reply with exactly one JSON object and nothing else."
                )
                if force_final:
                    break
                continue

            record.action = action.action

            # On a forced-final turn, ignore any further tool request.
            if force_final and action.action != "final":
                record.note = "ignored tool request on forced-final step"
                state.steps.append(record)
                trajectory.append(self._traj(record))
                self._debug("[Agent] Ignoring tool request; budget/step limit reached.")
                break

            if action.action == "web_search":
                observation = self._handle_search(action, state, record)
            elif action.action == "fetch_resource":
                observation = self._handle_fetch(action, state, record)
            elif action.action == "final":
                final_pkg = self._finalize(action.final, state)
                record.note = f"final with {len(final_pkg.resources)} resources"
                state.steps.append(record)
                trajectory.append(self._traj(record))
                status = "SUCCESS"
                self._say("[Agent] Ranking resources...")
                self._say("[Agent] Completed.")
                break

            state.steps.append(record)
            trajectory.append(self._traj(record))

        # If the model tried to finalize but its JSON was truncated/malformed,
        # recover the resources it *did* evaluate (keeping its scores/reasons)
        # rather than discarding its judgment and ranking by Tavily alone.
        if final_pkg is None and last_final_attempt:
            recovered = self._recover_final(last_final_attempt, state)
            if recovered is not None and recovered.resources:
                final_pkg = recovered
                status = "SUCCESS"
                error = None
                self._say("[Agent] Recovered the model's evaluation from a truncated reply.")

        # Last resort if the model never produced anything usable.
        if final_pkg is None:
            final_pkg, status, error = self._salvage(state, error)

        total_latency = time.perf_counter() - run_start
        n = len(final_pkg.resources) if final_pkg else 0
        self._say(
            f"[ResourceAgent] Qwen-agent generated in {total_latency:.1f}s "
            f"(llm {state.llm_latency_s:.1f}s, tavily {state.tavily_latency_s:.1f}s, "
            f"{n} items)"
        )
        result = AgentResult(
            package=final_pkg,
            state=state,
            status=status,
            error=error,
            total_latency_s=total_latency,
            trajectory=trajectory,
        )
        return result

    # -- step handlers -----------------------------------------------------

    def _handle_search(self, action: ParsedAction, state: AgentState,
                       record: StepRecord) -> str:
        """Execute one or more Tavily searches (in parallel). One observation back."""
        args = action.web_search
        remaining = self.max_search - state.search_calls
        if remaining <= 0:
            record.note = "search budget exhausted"
            self._debug("[Agent] Search budget exhausted; asking model to finalize.")
            return ("Search budget exhausted. Do not search again. "
                    "Fetch a seen URL or return the final result.")

        # Only run as many queries as the remaining budget allows.
        queries = list(args.queries)[:remaining]
        # Level cue + keep Tavily on automotive workshop topics (not
        # generic physics/chemistry when the model says "energy").
        queries = [
            formulate_tavily_query(q, state.student_query, state.skill_level)
            for q in queries
        ]
        record.arguments = {"queries": queries, "max_results": args.max_results}
        self._say("[Agent] Search required: YES")
        self._say(f"[Agent] Skill level: {state.skill_level}")
        for q in queries:
            self._say(f"[Agent] Query: {q}")
        self._say(f"[Tavily] Searching ({len(queries)} quer{'y' if len(queries)==1 else 'ies'}, parallel)...")

        responses = self._search_many(queries, args.max_results)

        total_new = 0
        total_hits = 0
        errors: list[str] = []
        record.tool_latency_s = max((r.latency_s for r in responses), default=0.0)
        state.tavily_latency_s += record.tool_latency_s  # parallel → wall time ≈ slowest
        for q, resp in zip(queries, responses):
            if resp.error:
                errors.append(resp.error)
                continue
            state.search_calls += 1
            state.search_queries.append(q)
            total_hits += len(resp.results)
            total_new += state.add_candidates(resp.results, q)

        if total_hits == 0:
            msg = errors[0] if errors else "no results"
            record.note = f"search_failed: {msg}"
            self._say(f"[Tavily] No results ({msg}).")
            return (f"web_search returned nothing ({msg}). If you cannot search, return a final "
                    "result; use an empty resources list if you have no candidates.")

        self._say(f"[Tavily] Retrieved {total_hits} candidates ({total_new} new).")
        dropped_views = self._drop_low_view_videos(state)
        dropped_asks = self._drop_help_seeking(state)
        dropped_shops = self._drop_shop_pages(state)
        dropped_profiles = self._drop_people_profiles(state)
        dropped_off = self._drop_off_domain(state)
        dropped_blocked = self._drop_unopenable_articles(state)
        self._say("[Agent] Evaluating candidates...")
        extras = []
        if dropped_views:
            extras.append(f"dropped {dropped_views} low-view videos")
        if dropped_asks:
            extras.append(f"dropped {dropped_asks} help-seeking posts")
        if dropped_shops:
            extras.append(f"dropped {dropped_shops} shop / buy pages")
        if dropped_profiles:
            extras.append(f"dropped {dropped_profiles} CV / profile pages")
        if dropped_off:
            extras.append(f"dropped {dropped_off} off-domain academic pages")
        if dropped_blocked:
            extras.append(f"dropped {dropped_blocked} unopenable articles")
        record.note = (
            f"retrieved {total_hits}, {total_new} new across {len(queries)} queries"
            + (f"; {'; '.join(extras)}" if extras else "")
        )
        extra = ""
        if dropped_views:
            extra += (f" Dropped {dropped_views} YouTube video(s) with fewer than "
                      f"{self.min_youtube_views:,} views — do not recommend those.")
        if dropped_asks:
            extra += (" Dropped posts that are people asking for resources "
                      "(Reddit/forum requests are not learning materials).")
        if dropped_shops:
            extra += (" Dropped storefronts and buy-the-book pages (Amazon, Goodreads, etc.). "
                      "Only recommend free online videos, articles, or readable PDFs.")
        if dropped_profiles:
            extra += (" Dropped CVs, LinkedIn profiles, and job pages. "
                      "Those are not learning resources.")
        if dropped_off:
            extra += (" Dropped off-domain science pages (fluid dynamics, chemical kinetics, "
                      "hydrology, etc.) that are not about the vehicle. "
                      "Only recommend clutch/engine/transmission workshop material.")
        if dropped_blocked:
            extra += (" Dropped article pages that cannot be opened "
                      "(Access Denied / 403). Do not recommend those URLs.")
        return (f"web_search ran {len(queries)} query(ies) and returned {total_hits} candidates "
                f"({total_new} new).{extra} Review candidates_seen in the state, then (optionally) "
                "fetch one article to verify, or return the final result.")

    def _search_many(self, queries: list[str], max_results: int):
        """Run Tavily searches concurrently (sequential for a single query)."""
        if len(queries) <= 1:
            return [self.tavily.search(queries[0], max_results=max_results)]
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(queries)) as ex:
            futures = [ex.submit(self.tavily.search, q, max_results) for q in queries]
            return [f.result() for f in futures]

    def _is_low_view_video(self, candidate: Candidate) -> bool:
        if self.min_youtube_views <= 0 or not is_youtube_url(candidate.url):
            return False
        if candidate.view_count is None:
            return False
        return candidate.view_count < self.min_youtube_views

    def _resolve_youtube_views(self, candidates: list[Candidate]) -> None:
        """Fill view_count from the snippet first, then the watch page if needed."""
        pending: list[Candidate] = []
        for c in candidates:
            if not is_youtube_url(c.url):
                continue
            if c.view_count is None:
                c.view_count = parse_view_count(f"{c.title} {c.snippet}")
            if c.view_count is None:
                pending.append(c)
        getter = getattr(self.fetcher, "get_youtube_views", None)
        if not pending or getter is None:
            return
        import concurrent.futures
        self._say("[Agent] Checking YouTube view counts...")
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, len(pending))) as ex:
            futs = {ex.submit(getter, c.url): c for c in pending}
            for fut in concurrent.futures.as_completed(futs):
                c = futs[fut]
                try:
                    c.view_count = fut.result()
                except Exception:
                    pass

    def _drop_low_view_videos(self, state: AgentState) -> int:
        """Remove YouTube candidates below the view threshold. Returns how many."""
        if self.min_youtube_views <= 0:
            return 0
        videos = [c for c in state.candidates if is_youtube_url(c.url)]
        if not videos:
            return 0
        self._resolve_youtube_views(videos)
        kept: list[Candidate] = []
        dropped = 0
        for c in state.candidates:
            if self._is_low_view_video(c):
                dropped += 1
                self._debug(
                    f"[Agent] Dropping low-view video ({format_views(c.view_count)}): {c.url}"
                )
                continue
            kept.append(c)
        state.candidates = kept
        if dropped:
            self._say(
                f"[Agent] Dropped {dropped} YouTube video(s) with under "
                f"{self.min_youtube_views:,} views."
            )
        return dropped

    def _drop_people_profiles(self, state: AgentState) -> int:
        """Remove CVs, LinkedIn, and job-profile pages."""
        kept = []
        dropped = 0
        for c in state.candidates:
            if is_people_profile_or_cv(c.url, c.title, c.snippet):
                dropped += 1
                self._debug(f"[Agent] Dropping CV/profile page: {c.title} ({c.url})")
                continue
            kept.append(c)
        state.candidates = kept
        if dropped:
            self._say(
                f"[Agent] Dropped {dropped} CV / LinkedIn / job-profile page(s)."
            )
        return dropped

    def _drop_shop_pages(self, state: AgentState) -> int:
        """Remove Amazon / bookstore / buy-the-book pages."""
        kept = []
        dropped = 0
        for c in state.candidates:
            if is_shop_or_buy_page(c.url, c.title, c.snippet):
                dropped += 1
                self._debug(f"[Agent] Dropping shop/buy page: {c.title} ({c.url})")
                continue
            kept.append(c)
        state.candidates = kept
        if dropped:
            self._say(
                f"[Agent] Dropped {dropped} storefront(s) / buy-the-book page(s)."
            )
        return dropped

    def _drop_off_domain(self, state: AgentState) -> int:
        """Remove physics/chemistry/hydrology pages that are not about the car."""
        kept = []
        dropped = 0
        for c in state.candidates:
            if is_off_domain_academic(c.url, c.title, c.snippet):
                dropped += 1
                self._debug(f"[Agent] Dropping off-domain page: {c.title} ({c.url})")
                continue
            kept.append(c)
        state.candidates = kept
        if dropped:
            self._say(
                f"[Agent] Dropped {dropped} off-domain page(s) "
                "(fluid dynamics / chemical kinetics / hydrology, not automotive)."
            )
        return dropped

    def _drop_help_seeking(self, state: AgentState) -> int:
        """Remove pages that are requests for resources, not resources themselves."""
        kept = []
        dropped = 0
        for c in state.candidates:
            if is_help_seeking(c.url, c.title, c.snippet):
                dropped += 1
                self._debug(f"[Agent] Dropping help-seeking post: {c.title} ({c.url})")
                continue
            kept.append(c)
        state.candidates = kept
        if dropped:
            self._say(
                f"[Agent] Dropped {dropped} post(s) that ask for resources "
                "(not actual learning material)."
            )
        return dropped

    def _handle_fetch(self, action: ParsedAction, state: AgentState,
                      record: StepRecord) -> str:
        """Fetch one seen URL. Returns the extracted text as the next observation."""
        url = action.fetch_resource.url
        record.arguments = {"url": url}

        if state.fetch_calls >= self.max_fetch:
            record.note = "fetch budget exhausted"
            self._debug("[Agent] Fetch budget exhausted; asking model to finalize.")
            return "Fetch budget exhausted. Return the final result now."

        candidate = state.find_candidate(url)
        if candidate is None:
            record.note = "fetch_unseen_url"
            self._debug(f"[Agent] Refused to fetch unseen URL: {url}")
            return ("You may only fetch a URL that appeared in search results. "
                    "Choose a URL from candidates_seen or return the final result.")

        state.fetch_calls += 1
        state.fetched_urls.append(url)
        self._say(f"[Agent] Fetching resource: {url}")

        result = self.fetcher.fetch(url, fallback_snippet=candidate.snippet)
        state.fetch_latency_s += result.latency_s
        record.tool_latency_s = result.latency_s

        candidate.fetched = True
        candidate.fetched_text = result.text
        candidate.fetch_error = result.error
        note = "ok" if result.ok and not result.fallback_used else (result.error or "fallback")
        record.note = f"fetch {note}"
        if result.fallback_used:
            self._say(f"[Agent] Fetch fell back to snippet ({result.error}).")
        if _is_unopenable_fetch_error(result.error) and not is_lenient_media_url(url):
            return (
                f"Fetched {url} FAILED: this page cannot be opened "
                f"({result.error or 'blocked'}). Do NOT recommend this URL. "
                "Pick a different article or return the final result."
            )

        excerpt = (result.text or "")[: self.fetch_observation_chars]
        flag = " (fallback to snippet)" if result.fallback_used else ""
        return (f"Fetched {url}{flag}. Title: {result.title or 'n/a'}\n"
                f"Extracted content:\n{excerpt}\n\n"
                "Use this to judge the resource, then fetch another seen URL or return the final result.")

    # -- finalization ------------------------------------------------------

    def _finalize(self, pkg: ResourcePackage, state: AgentState) -> ResourcePackage:
        """Clean the model's final package, then guarantee format balance.

        Steps: drop hallucinated/duplicate URLs, normalize resource_type from the
        real URL, backfill any missing category (video/article/book) from retrieved
        candidates, and interleave so the top of the list is balanced.
        """
        seen_norm = {c.norm_url: c for c in state.candidates}
        cleaned: list[ResourceItem] = []
        used: set[str] = set()

        for item in pkg.resources:
            norm = normalize_url(item.url)
            # Only keep URLs the agent actually retrieved (no fabrication).
            if norm not in seen_norm:
                self._debug(f"[Agent] Dropping non-retrieved URL from final: {item.url}")
                continue
            if norm in used:
                continue  # duplicate
            used.add(norm)
            cand = seen_norm[norm]
            if not item.title:
                item.title = cand.title
            if not item.source:
                item.source = cand.source
            if item.overall_score == 0.0:
                item.overall_score = round(
                    (item.relevance_score + item.authority_score + item.educational_value_score) / 3.0, 3
                )
            # Normalize the declared type to the real category.
            item.resource_type = classify_category(item.url, item.title, item.resource_type)
            if item.view_count is None:
                item.view_count = cand.view_count
            # Safety net: never ship a video we already know is under the view bar.
            if self._is_low_view_video(cand):
                pkg.rejected_resources.append(RejectedResource(
                    url=item.url, title=item.title or cand.title,
                    reason=(f"Too few YouTube views ({format_views(cand.view_count)}); "
                            f"need more than {self.min_youtube_views:,}."),
                ))
                used.discard(norm)
                continue
            if is_help_seeking(cand.url, cand.title, cand.snippet):
                pkg.rejected_resources.append(RejectedResource(
                    url=item.url, title=item.title or cand.title,
                    reason="Not a learning resource — this is someone asking for recommendations.",
                ))
                used.discard(norm)
                continue
            if is_shop_or_buy_page(item.url, item.title or cand.title, cand.snippet):
                pkg.rejected_resources.append(RejectedResource(
                    url=item.url, title=item.title or cand.title,
                    reason="Discarded: storefront / buy-the-book page, not a free online resource.",
                ))
                used.discard(norm)
                continue
            if is_people_profile_or_cv(item.url, item.title or cand.title, cand.snippet):
                pkg.rejected_resources.append(RejectedResource(
                    url=item.url, title=item.title or cand.title,
                    reason="Discarded: CV / LinkedIn / job profile, not a lesson resource.",
                ))
                used.discard(norm)
                continue
            if is_off_domain_academic(item.url, item.title or cand.title, cand.snippet):
                pkg.rejected_resources.append(RejectedResource(
                    url=item.url, title=item.title or cand.title,
                    reason="Discarded: off-domain science (not automotive workshop).",
                ))
                used.discard(norm)
                continue
            if (
                not is_lenient_media_url(item.url)
                and _is_unopenable_fetch_error(cand.fetch_error)
            ):
                pkg.rejected_resources.append(RejectedResource(
                    url=item.url, title=item.title or cand.title,
                    reason="Discarded: page cannot be opened (Access Denied or blocked).",
                ))
                used.discard(norm)
                continue
            cleaned.append(item)

        # Backfill any missing category from retrieved candidates (real URLs only),
        # never resurrecting a resource the model rejected.
        rejected_urls = {normalize_url(r.url) for r in pkg.rejected_resources if r.url}
        self._backfill_missing_categories(cleaned, used, state, rejected_urls)

        # Balance, then drop links that don't actually resolve (replacing when possible).
        balanced = self._balance_order(cleaned, limit=6)
        pkg.resources = self._ensure_reachable(balanced, state, pkg.rejected_resources)
        if not pkg.search_queries:
            pkg.search_queries = list(state.search_queries)
        pkg.student_query = state.student_query
        pkg.skill_level = state.skill_level
        return pkg

    def _level_pool(self, cat: str, state: AgentState, used: set[str],
                    rejected_urls: set[str]):
        """Retrieved candidates for a category that are (a) not already used,
        (b) not rejected by the model, and (c) appropriate for the skill level.
        Sorted best-first by retrieval score. Wrong-level items are excluded so
        we never auto-insert a basic resource for an advanced learner."""
        pool = [
            c for c in state.candidates
            if normalize_url(c.url) not in used
            and normalize_url(c.url) not in rejected_urls
            and classify_category(c.url, c.title) == cat
            and not is_wrong_level(c.url, c.title, state.skill_level)
            and not is_help_seeking(c.url, c.title, c.snippet)
            and not is_shop_or_buy_page(c.url, c.title, c.snippet)
            and not is_people_profile_or_cv(c.url, c.title, c.snippet)
            and not is_off_domain_academic(c.url, c.title, c.snippet)
            and not self._is_low_view_video(c)
            and not (
                not is_lenient_media_url(c.url)
                and _is_unopenable_fetch_error(c.fetch_error)
            )
        ]
        pool.sort(key=lambda c: c.tavily_score, reverse=True)
        return pool

    def _backfill_missing_categories(
        self, cleaned: list[ResourceItem], used: set[str], state: AgentState,
        rejected_urls: set[str] | None = None,
    ) -> None:
        """Add the best retrieved candidate for any category not yet present."""
        rejected_urls = rejected_urls or set()
        present = {classify_category(it.url, it.title, it.resource_type) for it in cleaned}
        for cat in CATEGORY_ORDER:
            if cat in present:
                continue
            pool = self._level_pool(cat, state, used, rejected_urls)
            if not pool:
                self._debug(f"[Agent] No level-appropriate {cat} candidate to backfill; omitting.")
                continue
            c = pool[0]
            used.add(normalize_url(c.url))
            score = round(min(1.0, c.tavily_score), 3)
            cleaned.append(ResourceItem(
                title=c.title, url=c.url, source=c.source, resource_type=cat,
                relevance_score=score, authority_score=0.0, educational_value_score=0.0,
                overall_score=score, view_count=c.view_count,
                reason=f"Included to keep the mix balanced (adds a {cat} resource).",
            ))
            self._debug(f"[Agent] Backfilled a {cat}: {c.url}")

    @staticmethod
    def _balance_order(items: list[ResourceItem], limit: int) -> list[ResourceItem]:
        """Interleave items so each category appears near the top, then fill by score."""
        buckets: dict[str, list[ResourceItem]] = {c: [] for c in CATEGORY_ORDER}
        for it in items:
            buckets[classify_category(it.url, it.title, it.resource_type)].append(it)
        for cat in buckets:
            buckets[cat].sort(key=lambda r: -r.overall_score)

        selected: list[ResourceItem] = []
        # First: one best from each category (video, article, book).
        for cat in CATEGORY_ORDER:
            if buckets[cat]:
                selected.append(buckets[cat].pop(0))
        # Then: fill remaining slots by overall score across all categories.
        rest = [it for cat in CATEGORY_ORDER for it in buckets[cat]]
        rest.sort(key=lambda r: -r.overall_score)
        selected.extend(rest[: max(0, limit - len(selected))])

        for i, it in enumerate(selected, start=1):
            it.rank = i
        return selected

    # -- link liveness -----------------------------------------------------

    def _check_urls(self, urls: list[str]) -> dict[str, tuple[bool, str]]:
        """Concurrently probe URLs. Fail-open: checker errors count as alive."""
        import concurrent.futures

        results: dict[str, tuple[bool, str]] = {}
        urls = list(dict.fromkeys(urls))  # de-dupe, keep order
        if not urls:
            return results
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, len(urls))) as ex:
            futures = {ex.submit(self.fetcher.check_alive, u): u for u in urls}
            for fut in concurrent.futures.as_completed(futures):
                u = futures[fut]
                try:
                    results[u] = fut.result()
                except Exception as exc:  # never drop a link because the checker broke
                    results[u] = (True, f"check_error_{type(exc).__name__}")
        return results

    def _ensure_reachable(self, resources: list[ResourceItem], state: AgentState,
                          rejected: list[RejectedResource]) -> list[ResourceItem]:
        """Drop resources whose URL does not resolve; replace with a live
        same-category candidate when one exists. Dead links go to `rejected`."""
        if not self.verify_links or not resources:
            return resources

        self._say("[Agent] Verifying links...")
        liveness = self._check_urls([r.url for r in resources])
        alive = [r for r in resources if liveness.get(r.url, (True, ""))[0]]
        dead = [r for r in resources if not liveness.get(r.url, (True, ""))[0]]
        if not dead:
            return resources

        used = {normalize_url(r.url) for r in resources}
        # Don't replace a dead link with something the model rejected.
        rejected_urls = {normalize_url(r.url) for r in rejected if r.url}
        rejected_urls |= {normalize_url(d.url) for d in dead}
        replacements: list[ResourceItem] = []
        for d in dead:
            reason = liveness.get(d.url, (False, "unreachable"))[1]
            self._debug(f"[Agent] Dropping unreachable link ({reason}): {d.url}")
            rejected.append(RejectedResource(
                url=d.url, title=d.title,
                reason=f"Discarded: page cannot be opened ({reason}).",
            ))
            cat = classify_category(d.url, d.title, d.resource_type)
            # Only level-appropriate, non-rejected candidates are eligible.
            pool = self._level_pool(cat, state, used, rejected_urls)[:4]
            checks = self._check_urls([c.url for c in pool])
            repl = next((c for c in pool if checks.get(c.url, (False, ""))[0]), None)
            if repl is not None:
                used.add(normalize_url(repl.url))
                score = round(min(1.0, repl.tavily_score), 3)
                replacements.append(ResourceItem(
                    title=repl.title, url=repl.url, source=repl.source, resource_type=cat,
                    relevance_score=score, authority_score=0.0, educational_value_score=0.0,
                    overall_score=score, view_count=repl.view_count,
                    reason=f"Replaced an unreachable {cat} link with a working one.",
                ))
                self._debug(f"[Agent] Replaced with live {cat}: {repl.url}")

        return self._balance_order(alive + replacements, limit=6)

    def _recover_final(self, raw: str, state: AgentState) -> ResourcePackage | None:
        """Rebuild a package from a truncated final reply, preserving the model's
        own resource evaluation, then run the normal finalize pipeline."""
        dicts = recover_resource_items(raw)
        if not dicts:
            return None
        items: list[ResourceItem] = []
        for d in dicts:
            fields = {k: d.get(k) for k in ResourceItem.model_fields if k in d}
            try:
                items.append(ResourceItem(**fields))
            except Exception:
                try:
                    items.append(ResourceItem(url=str(d.get("url", "")).strip(),
                                              title=str(d.get("title", ""))))
                except Exception:
                    continue
        if not items:
            return None
        self._debug(f"[Agent] Recovered {len(items)} resource(s) from truncated final.")
        pkg = ResourcePackage(
            student_query=state.student_query,
            skill_level=state.skill_level,
            search_required=state.search_calls > 0,
            search_queries=list(state.search_queries),
            resources=items,
            rejected_resources=[],
        )
        # Reuse the happy-path cleanup: drop hallucinated URLs, normalize types,
        # backfill missing categories, balance, and verify links.
        return self._finalize(pkg, state)

    def _salvage(self, state: AgentState, prior_error: str | None):
        """Build a best-effort package if the model failed to finalize.

        This is a safety net, not the primary path. It ranks retrieved
        candidates by Tavily score so the caller still gets structured output.
        """
        if not state.candidates:
            pkg = ResourcePackage(
                student_query=state.student_query,
                skill_level=state.skill_level,
                search_required=state.search_calls > 0,
                search_queries=list(state.search_queries),
                resources=[],
                rejected_resources=[],
            )
            return pkg, "FAILED", prior_error or "no candidates and no valid final output"

        # Build items from ALL retrieved candidates, classified by real URL,
        # then balance across video/article/book (same rule as the happy path).
        items = [
            ResourceItem(
                title=c.title,
                url=c.url,
                source=c.source,
                resource_type=classify_category(c.url, c.title),
                relevance_score=round(min(1.0, c.tavily_score), 3),
                authority_score=0.0,
                educational_value_score=0.0,
                overall_score=round(min(1.0, c.tavily_score), 3),
                view_count=c.view_count,
                reason="Fallback ranking by retrieval score (model did not return valid final JSON).",
            )
            for c in state.candidates
        ]
        rejected: list[RejectedResource] = []
        resources = self._ensure_reachable(
            self._balance_order(items, limit=6), state, rejected
        )
        pkg = ResourcePackage(
            student_query=state.student_query,
            skill_level=state.skill_level,
            search_required=state.search_calls > 0,
            search_queries=list(state.search_queries),
            resources=resources,
            rejected_resources=rejected,
        )
        self._say("[Agent] Model did not return valid final JSON; used fallback ranking.")
        return pkg, "PARTIAL", prior_error or "used fallback ranking"

    # -- message builders --------------------------------------------------

    def _initial_user_message(self, student_query: str, skill_level: str) -> str:
        hint = _LEVEL_QUERY_HINTS.get(skill_level, _LEVEL_QUERY_HINTS["beginner"])
        return (
            f"Student question:\n{student_query}\n\n"
            f"Student skill level: {skill_level.upper()}. "
            f"Tailor your search queries AND your selection to this level "
            f"({hint}). Only recommend resources appropriate for a {skill_level} learner.\n"
            "DOMAIN: this is an automotive workshop tutor. Every search query must be about "
            "the car (clutch, engine RPM, transmission, battery, etc.). "
            "Never search fluid dynamics, chemical kinetics, groundwater, or generic physics.\n"
            f"Tool budget: max_search_calls={self.max_search}, "
            f"max_fetch_calls={self.max_fetch}, max_agent_steps={self.max_steps}.\n"
            "You have not been given any resources yet. Decide your first action and "
            "emit exactly one JSON action object as specified."
        )

    def _turn_message(self, state: AgentState, observation: str, force_final: bool) -> str:
        """Build the single dynamic user message for this turn (bounded size)."""
        state_view = state.render_state_message(self.max_search, self.max_fetch, self.max_steps)
        if force_final:
            instruction = self._force_final_message()
        else:
            instruction = ("Decide the next action (web_search, fetch_resource, or final) "
                           "and emit exactly one JSON object.")
        return (
            f"Observation:\n{observation}\n\n"
            f"Current state:\n{state_view}\n\n"
            f"{instruction}"
        )

    def _force_final_message(self) -> str:
        return (
            "You have reached the step/tool budget. Do NOT call any more tools. "
            "Emit the final JSON object now: {\"action\": \"final\", \"result\": {...}}. "
            "Use only URLs from candidates you have already seen."
        )

    @staticmethod
    def _traj(record: StepRecord) -> dict[str, Any]:
        return {
            "step": record.step,
            "action": record.action,
            "arguments": record.arguments,
            "note": record.note,
            "parse_error": record.parse_error,
            "llm_latency_s": round(record.llm_latency_s, 3),
            "tool_latency_s": round(record.tool_latency_s, 3),
        }
