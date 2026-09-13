"""URL normalization and duplicate detection.

Goal: recognize that these point at the same underlying resource:
    https://example.com/page
    https://example.com/page/
    https://example.com/page?utm_source=test
    HTTP://Example.com/page#section
"""

from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

# Query params that never change the underlying content (tracking / analytics).
_TRACKING_PREFIXES = ("utm_",)
_TRACKING_KEYS = {
    "gclid",
    "fbclid",
    "mc_cid",
    "mc_eid",
    "ref",
    "ref_src",
    "igshid",
    "spm",
    "yclid",
    "_hsenc",
    "_hsmi",
}


def is_probably_url(value: str, max_length: int = 2048) -> bool:
    """Cheap sanity check used before fetching."""
    if not value or not isinstance(value, str):
        return False
    value = value.strip()
    if len(value) > max_length:
        return False
    try:
        parts = urlsplit(value)
    except ValueError:
        return False
    return parts.scheme in {"http", "https"} and bool(parts.netloc)


def domain_of(url: str) -> str:
    """Return the lowercase host without a leading 'www.'."""
    try:
        host = urlsplit(url).netloc.lower()
    except ValueError:
        return ""
    if "@" in host:
        host = host.split("@", 1)[1]
    if host.startswith("www."):
        host = host[4:]
    return host


def _clean_query(query: str) -> str:
    kept = []
    for key, val in parse_qsl(query, keep_blank_values=True):
        low = key.lower()
        if low in _TRACKING_KEYS:
            continue
        if any(low.startswith(pref) for pref in _TRACKING_PREFIXES):
            continue
        kept.append((key, val))
    kept.sort()  # order-insensitive
    return urlencode(kept)


def normalize_url(url: str) -> str:
    """Return a canonical form for equality/dedup comparisons.

    - lowercases scheme and host, strips 'www.'
    - drops fragments
    - removes tracking query params and sorts the rest
    - removes a trailing slash on the path (except root '/')
    - drops default ports (:80, :443)
    """
    if not url or not isinstance(url, str):
        return ""
    url = url.strip()
    try:
        parts = urlsplit(url)
    except ValueError:
        return url

    scheme = (parts.scheme or "http").lower()
    host = parts.netloc.lower()

    # Strip credentials and default ports.
    if "@" in host:
        host = host.split("@", 1)[1]
    if scheme == "http" and host.endswith(":80"):
        host = host[: -len(":80")]
    elif scheme == "https" and host.endswith(":443"):
        host = host[: -len(":443")]
    if host.startswith("www."):
        host = host[4:]

    path = parts.path or "/"
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")

    query = _clean_query(parts.query)
    return urlunsplit((scheme, host, path, query, ""))


def same_resource(url_a: str, url_b: str) -> bool:
    """True if two URLs normalize to the same canonical resource."""
    return normalize_url(url_a) == normalize_url(url_b)


def dedupe_by_url(items, url_key: str = "url"):
    """Deduplicate a list of dicts by normalized URL, preserving first occurrence."""
    seen: set[str] = set()
    out = []
    for item in items:
        raw = item.get(url_key, "") if isinstance(item, dict) else ""
        norm = normalize_url(raw)
        if not norm or norm in seen:
            continue
        seen.add(norm)
        out.append(item)
    return out
