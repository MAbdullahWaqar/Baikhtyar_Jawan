"""⑥ Filter: remove results a learner should never be sent to.

Runs on the merged, de-duplicated candidates before ranking. Each removal
records a reason so the response can say what was dropped and why. Broken
links are checked later (⑨) on the few results actually selected, because
opening every candidate would be slow.
"""
from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit

from ..agent.resource_agent import (is_help_seeking, is_off_domain_academic, is_people_profile_or_cv,
                                    is_shop_or_buy_page)
from ..models.resource_search import SearchResult, Source
from .ddgs_provider import is_usable_url

# Social media and Q&A sites: posts and threads, not lessons.
SOCIAL_HOSTS = (
    "facebook.com", "fb.com", "instagram.com", "tiktok.com", "twitter.com", "x.com", "threads.net",
    "pinterest.", "reddit.com", "quora.com", "snapchat.com", "whatsapp.com", "t.me", "telegram.",
    "discord.", "tumblr.com",
)
# Upload mirrors that wrap other people's documents behind sign-up walls or ads.
MIRROR_HOSTS = (
    "scribd.com", "studocu.com", "coursehero.com", "slideshare.net", "pdfcoffee.com", "dokumen.",
    "vdocuments.", "documents.pub", "fliphtml5.com", "issuu.com", "yumpu.com", "pdfdrive.",
    "studylib.net", "manualslib.com", "doku.pub", "kupdf.", "epdf.",
)
# Homework-answer and marketplace sites.
OTHER_BLOCKED_HOSTS = (
    "chegg.com", "brainly.", "bartleby.com", "numerade.com", "justanswer.com", "answers.com",
    "alibaba.com", "aliexpress.", "made-in-china.com", "indiamart.com", "tradeindia.com", "daraz.pk",
    "olx.", "etsy.com",
)


@dataclass(frozen=True)
class Removed:
    url: str
    reason: str


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").casefold().removeprefix("www.")


def _host_matches(host: str, markers: tuple[str, ...]) -> bool:
    for marker in markers:
        if marker.endswith("."):  # prefix marker, e.g. "pinterest." matches pinterest.co.uk
            if host.startswith(marker) or f".{marker}" in f".{host}":
                return True
        elif host == marker or host.endswith("." + marker):
            return True
    return False


def removal_reason(result: SearchResult, language: str | None = None) -> str | None:
    """Why this result must not be shown, or None when it is acceptable."""
    url, title, snippet = result.url, result.title, result.snippet
    if not title.strip():
        return "no_title"
    if not is_usable_url(url):
        return "unusable_url"
    if result.source == Source.local:
        return None  # the curriculum catalogue is curated by the team
    host = _host(url)
    if _host_matches(host, SOCIAL_HOSTS):
        return "social_media"
    if _host_matches(host, MIRROR_HOSTS):
        return "document_mirror"
    if _host_matches(host, OTHER_BLOCKED_HOSTS):
        return "answers_or_marketplace"
    if is_shop_or_buy_page(url, title, snippet):
        return "shop_page"
    if is_people_profile_or_cv(url, title, snippet):
        return "cv_or_profile"
    if is_help_seeking(url, title, snippet):
        return "request_not_resource"
    if is_off_domain_academic(url, title, snippet):
        return "off_domain"
    if language in ("en", "ur") and result.language not in ("unknown", language):
        return "wrong_language"
    return None


def filter_results(results: list[SearchResult], language: str | None = None
                   ) -> tuple[list[SearchResult], list[Removed]]:
    kept, removed = [], []
    for result in results:
        reason = removal_reason(result, language)
        if reason:
            removed.append(Removed(result.url, reason))
        else:
            kept.append(result)
    return kept, removed


def summarize(removed: list[Removed]) -> str:
    counts: dict[str, int] = {}
    for item in removed:
        counts[item.reason] = counts.get(item.reason, 0) + 1
    return ", ".join(f"{reason}={count}" for reason, count in sorted(counts.items()))
