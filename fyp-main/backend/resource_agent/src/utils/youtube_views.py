"""Parse YouTube view counts from search snippets or watch-page HTML.

Used as a quality gate: obscure videos (a handful of views) are not useful
learning resources. No extra API key — we only read public page text.
"""

from __future__ import annotations

import re

from .url_utils import domain_of

_YT_HOSTS = frozenset({
    "youtube.com",
    "youtu.be",
    "m.youtube.com",
    "music.youtube.com",
    "youtube-nocookie.com",
})

# 1.2M views / 50K views / 3.4B views
_ABBREV = re.compile(
    r"(?P<num>\d+(?:[.,]\d+)?)\s*(?P<suf>[kmb])\s*views?\b",
    re.IGNORECASE,
)
# 1,234,567 views  /  5 views  /  120000 views
_PLAIN = re.compile(
    r"(?P<num>\d{1,3}(?:,\d{3})+|\d+)\s*views?\b",
    re.IGNORECASE,
)
# YouTube watch-page JSON / microdata
_JSON_QUOTED = re.compile(r'"viewCount"\s*:\s*"(\d+)"')
_JSON_BARE = re.compile(r'"viewCount"\s*:\s*(\d+)')
_META_COUNT = re.compile(
    r'itemprop=["\']interactionCount["\'][^>]*content=["\'](\d+)["\']'
    r'|content=["\'](\d+)["\'][^>]*itemprop=["\']interactionCount["\']',
    re.IGNORECASE,
)


def is_youtube_url(url: str) -> bool:
    host = domain_of(url or "")
    return host in _YT_HOSTS or host.endswith(".youtube.com")


def parse_view_count(text: str) -> int | None:
    """Best-effort view count from a snippet, title, or HTML fragment."""
    if not text:
        return None
    quoted = _JSON_QUOTED.search(text)
    if quoted:
        return int(quoted.group(1))
    bare = _JSON_BARE.search(text)
    if bare:
        return int(bare.group(1))
    meta = _META_COUNT.search(text)
    if meta:
        return int(meta.group(1) or meta.group(2))
    abbrev = _ABBREV.search(text)
    if abbrev:
        return _from_abbrev(abbrev.group("num"), abbrev.group("suf"))
    plain = _PLAIN.search(text)
    if plain:
        return int(plain.group("num").replace(",", ""))
    return None


def extract_view_count_from_html(html: str) -> int | None:
    """Prefer the structured viewCount in a YouTube watch page, then fall back."""
    if not html:
        return None
    return parse_view_count(html)


def format_views(n: int | None) -> str:
    if n is None:
        return ""
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.1f}B views".replace(".0B", "B")
    if n >= 1_000_000:
        v = n / 1_000_000
        return (f"{v:.1f}M views" if v < 10 else f"{int(round(v))}M views").replace(".0M", "M")
    if n >= 1_000:
        v = n / 1_000
        return (f"{v:.1f}K views" if v < 10 else f"{int(round(v))}K views").replace(".0K", "K")
    return f"{n} views"


def _from_abbrev(num: str, suf: str) -> int:
    n = float(num.replace(",", "."))
    mul = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}[suf.lower()]
    return int(n * mul)
