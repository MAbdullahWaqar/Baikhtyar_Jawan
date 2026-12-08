"""Lightweight webpage fetcher for inspecting promising candidates.

Fetches a single URL, extracts the main readable text, and truncates it so we
never dump a huge page into the model. Fails gracefully; the agent falls back
to the Tavily snippet when a fetch fails.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import requests

try:
    from bs4 import BeautifulSoup
except Exception:  # pragma: no cover - bs4 is a declared dependency
    BeautifulSoup = None  # type: ignore

from ..utils.url_utils import domain_of, is_probably_url
from ..utils.youtube_views import extract_view_count_from_html, is_youtube_url

# Tags whose text is never useful content.
_STRIP_TAGS = ("script", "style", "noscript", "template", "svg", "canvas",
               "nav", "footer", "header", "aside", "form", "iframe")

# Heuristic markers that a page is a paywall / login / bot wall.
_BLOCK_MARKERS = (
    "enable javascript", "are you a robot", "captcha", "subscribe to continue",
    "sign in to read", "access denied", "403 forbidden",
)

# Student-facing denial pages (Akamai/AutoZone, Cloudflare hard-block, etc.).
# These must never be recommended — a real browser also cannot open them.
_UNOPENABLE_BODY_MARKERS = (
    "access denied",
    "you don't have permission to access",
    "you do not have permission to access",
    "403 forbidden",
    "errors.edgesuite.net",
    "sorry, you have been blocked",
    "the requested url was rejected",
)

# Videos/bookstore pages often 403 a bot probe even when a student can open them.
_LENIENT_HOST_MARKERS = (
    "youtube.com", "youtu.be", "vimeo.com",
    "books.google",
    "openlibrary.org", "archive.org",
)

_BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def page_looks_unopenable(text: str) -> bool:
    """True when HTML/text is an Access Denied / hard-block interstitial."""
    lowered = (text or "")[:4000].lower()
    return any(marker in lowered for marker in _UNOPENABLE_BODY_MARKERS)


def is_lenient_media_url(url: str) -> bool:
    """YouTube / bookstore hosts: bot 403s are not proof a student cannot open them."""
    if is_youtube_url(url):
        return True
    host = domain_of(url)
    blob = f"{host} {url}".lower()
    return any(marker in blob for marker in _LENIENT_HOST_MARKERS)


@dataclass
class FetchResult:
    url: str
    ok: bool
    title: str = ""
    text: str = ""
    status_code: int | None = None
    content_type: str = ""
    truncated: bool = False
    latency_s: float = 0.0
    error: str | None = None
    fallback_used: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "url": self.url,
            "ok": self.ok,
            "title": self.title,
            "text": self.text,
            "status_code": self.status_code,
            "content_type": self.content_type,
            "truncated": self.truncated,
            "latency_s": round(self.latency_s, 3),
            "error": self.error,
            "fallback_used": self.fallback_used,
        }


class WebFetcher:
    def __init__(
        self,
        max_page_chars: int = 6000,
        request_timeout: int = 15,
        max_bytes: int = 2_000_000,
        max_url_length: int = 2048,
        user_agent: str = "ResourceAgent/1.0 (+local educational resource agent)",
        verify_timeout: int = 6,
    ):
        self.max_page_chars = max_page_chars
        self.request_timeout = request_timeout
        self.max_bytes = max_bytes
        self.max_url_length = max_url_length
        self.user_agent = user_agent
        self.verify_timeout = verify_timeout
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": user_agent})

    # Rate-limit / awkward method codes: the page likely exists for a browser.
    _ALIVE_BUT_BLOCKED = frozenset({405, 406, 409, 429, 999})
    # Codes that mean a student clicking the link will not get the article.
    _UNOPENABLE_STATUS = frozenset({401, 403, 404, 410, 451})

    def check_alive(self, url: str, timeout: int | None = None) -> tuple[bool, str]:
        """Fast openability probe. Returns (openable, reason).

        Drops pages a student cannot open: timeouts, DNS errors, 404/410,
        401/403 Access Denied walls (e.g. AutoZone/Akamai), and HTML whose
        body is an Access Denied interstitial even on HTTP 200.

        YouTube and bookstore hosts are lenient on 401/403 because those
        sites often bot-block probes while still loading in a real browser.

        Never raises. Unexpected checker errors fail-open so we don't
        wrongly discard a good link.
        """
        if not is_probably_url(url, max_length=self.max_url_length):
            return False, "invalid_url"
        timeout = timeout or self.verify_timeout
        try:
            resp = self._session.get(
                url,
                timeout=timeout,
                stream=True,
                allow_redirects=True,
                headers=_BROWSER_HEADERS,
            )
            code = resp.status_code
            prefix = b""
            try:
                for chunk in resp.iter_content(chunk_size=4096):
                    if not chunk:
                        break
                    prefix += chunk
                    if len(prefix) >= 8192:
                        break
            except requests.RequestException:
                prefix = b""
            finally:
                resp.close()
        except requests.Timeout:
            return False, f"timeout_after_{timeout}s"
        except requests.RequestException as exc:
            return False, f"unreachable_{type(exc).__name__}"

        try:
            text = prefix.decode(resp.encoding or "utf-8", errors="replace")
        except (LookupError, UnicodeDecodeError, TypeError):
            text = prefix.decode("utf-8", errors="replace")

        if page_looks_unopenable(text):
            return False, "access_denied_page"
        if code in self._UNOPENABLE_STATUS:
            if is_lenient_media_url(url) and code in (401, 403):
                return True, f"ok_blocked_{code}"
            return False, f"http_{code}"
        if code in self._ALIVE_BUT_BLOCKED:
            return True, f"ok_blocked_{code}"
        if code >= 400:
            return False, f"http_{code}"
        return True, f"ok_{code}"

    def get_youtube_views(self, url: str, timeout: int | None = None) -> int | None:
        """Read the public view count from a YouTube watch page.

        Streams a bounded prefix of the HTML and parses viewCount. Returns None
        if the URL is not YouTube or the count cannot be read (blocked/timeout).
        Does not raise.
        """
        if not is_youtube_url(url) or not is_probably_url(url, max_length=self.max_url_length):
            return None
        timeout = timeout or self.verify_timeout
        try:
            resp = self._session.get(
                url,
                timeout=timeout,
                stream=True,
                allow_redirects=True,
                headers={
                    # YouTube's watch page omits viewCount for non-browser UAs.
                    "User-Agent": (
                        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/122.0.0.0 Safari/537.36"
                    ),
                    "Accept-Language": "en-US,en;q=0.9",
                    "Accept": "text/html,application/xhtml+xml",
                },
            )
        except requests.RequestException:
            return None
        if resp.status_code >= 400:
            resp.close()
            return None
        chunks: list[bytes] = []
        total = 0
        # viewCount sits late in the watch-page payload (~1 MB).
        limit = min(self.max_bytes, 1_600_000)
        found = False
        try:
            for chunk in resp.iter_content(chunk_size=65536):
                if not chunk:
                    break
                chunks.append(chunk)
                total += len(chunk)
                if b'"viewCount"' in chunk:
                    found = True
                    break
                if total >= limit:
                    break
            # Key may have been split across two chunks; do one join-check.
            if not found and b'"viewCount"' in b"".join(chunks):
                found = True
        except requests.RequestException:
            return None
        finally:
            resp.close()
        try:
            html = b"".join(chunks).decode(resp.encoding or "utf-8", errors="replace")
        except (LookupError, UnicodeDecodeError):
            html = b"".join(chunks).decode("utf-8", errors="replace")
        return extract_view_count_from_html(html)

    def fetch(self, url: str, fallback_snippet: str = "") -> FetchResult:
        start = time.perf_counter()

        if not is_probably_url(url, max_length=self.max_url_length):
            return self._fallback(url, fallback_snippet, start, "invalid_or_too_long_url")

        try:
            resp = self._session.get(
                url,
                timeout=self.request_timeout,
                stream=True,
                allow_redirects=True,
            )
        except requests.Timeout:
            return self._fallback(url, fallback_snippet, start, f"timeout_after_{self.request_timeout}s")
        except requests.RequestException as exc:
            return self._fallback(url, fallback_snippet, start, f"request_error: {exc}")

        status = resp.status_code
        content_type = resp.headers.get("Content-Type", "")

        if status >= 400:
            resp.close()
            error = "access_denied_page" if status in (401, 403) else f"http_{status}"
            return self._fallback(url, fallback_snippet, start, error, status_code=status)

        if "html" not in content_type and "text" not in content_type and content_type:
            resp.close()
            return self._fallback(url, fallback_snippet, start,
                                  f"unsupported_content_type: {content_type}", status_code=status)

        # Read up to max_bytes only.
        chunks: list[bytes] = []
        total = 0
        try:
            for chunk in resp.iter_content(chunk_size=16384):
                if not chunk:
                    break
                chunks.append(chunk)
                total += len(chunk)
                if total >= self.max_bytes:
                    break
        except requests.RequestException as exc:
            resp.close()
            return self._fallback(url, fallback_snippet, start, f"read_error: {exc}", status_code=status)
        finally:
            resp.close()

        encoding = resp.encoding or "utf-8"
        try:
            html = b"".join(chunks).decode(encoding, errors="replace")
        except (LookupError, UnicodeDecodeError):
            html = b"".join(chunks).decode("utf-8", errors="replace")

        title, text = self._extract(html)

        if not text.strip():
            return self._fallback(url, fallback_snippet, start, "empty_after_extraction",
                                  status_code=status, content_type=content_type)

        lowered = text[:2000].lower()
        if page_looks_unopenable(text) or (
            any(marker in lowered for marker in _BLOCK_MARKERS) and len(text) < 800
        ):
            error = "access_denied_page" if page_looks_unopenable(text) else "blocked_or_paywall"
            return self._fallback(url, fallback_snippet, start, error,
                                  status_code=status, content_type=content_type)

        truncated = False
        if len(text) > self.max_page_chars:
            text = text[: self.max_page_chars].rsplit(" ", 1)[0] + " ..."
            truncated = True

        return FetchResult(
            url=url,
            ok=True,
            title=title,
            text=text,
            status_code=status,
            content_type=content_type,
            truncated=truncated,
            latency_s=time.perf_counter() - start,
        )

    # -- helpers -----------------------------------------------------------

    def _extract(self, html: str) -> tuple[str, str]:
        if BeautifulSoup is None:
            # Extremely defensive fallback if bs4 is missing.
            return "", " ".join(html.split())[: self.max_page_chars]

        soup = BeautifulSoup(html, "html.parser")
        title = ""
        if soup.title and soup.title.string:
            title = soup.title.string.strip()

        for tag in soup(list(_STRIP_TAGS)):
            tag.decompose()

        # Prefer <main>/<article> if present, else body.
        main = soup.find("main") or soup.find("article") or soup.body or soup
        parts = []
        for element in main.find_all(["h1", "h2", "h3", "h4", "p", "li", "pre", "code"]):
            chunk = element.get_text(" ", strip=True)
            if chunk and len(chunk) > 1:
                parts.append(chunk)
        text = "\n".join(parts) if parts else main.get_text(" ", strip=True)
        text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
        return title, text

    def _fallback(
        self,
        url: str,
        snippet: str,
        start: float,
        error: str,
        status_code: int | None = None,
        content_type: str = "",
    ) -> FetchResult:
        return FetchResult(
            url=url,
            ok=bool(snippet.strip()),
            title="",
            text=snippet.strip(),
            status_code=status_code,
            content_type=content_type,
            truncated=False,
            latency_s=time.perf_counter() - start,
            error=error,
            fallback_used=True,
        )
