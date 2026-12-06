"""⑨ Verify: open each selected link before it reaches the learner.

Same policy as `WebFetcher.check_alive`: a page a student cannot open
(404/410, 401/403 walls, "Access Denied" bodies, timeouts) is dropped. On top
of that:
  * PDFs must really be PDFs (the first bytes are read, not the whole file);
  * pages whose <title> says "404" / "page not found" are dropped (soft 404s);
  * YouTube videos are checked through oEmbed, which answers 404 for removed
    or private videos without loading the watch page;
  * bot challenges (202, 429, Cloudflare "Just a moment") mean the page exists
    for a browser, so the link is kept with status ok_blocked_<code>.

Results are remembered for a few hours so the same link is not re-opened on
every question. Never raises.
"""
from __future__ import annotations

import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from html import unescape

import requests

from ..models.resource_search import ResourceType, SearchResult
from ..utils.youtube_views import is_youtube_url
from .web_fetcher import _BROWSER_HEADERS, is_lenient_media_url, page_looks_unopenable

ALIVE_BUT_BLOCKED = frozenset({202, 405, 406, 409, 429, 999})
UNOPENABLE = frozenset({401, 403, 404, 410, 451})
SOFT_404 = re.compile(r"\b404\b|not found|page (?:does not|doesn't|can't|cannot) (?:exist|be found)|"
                      r"no longer available", re.I)
CHALLENGE = re.compile(r"just a moment|attention required|checking your browser|verify you are human", re.I)
HTML_READ_BYTES = 65536
PDF_READ_BYTES = 2048
MEMORY_SECONDS = 6 * 3600


@dataclass(frozen=True)
class LinkStatus:
    ok: bool
    status: str
    network_failure: bool = False  # our connection failed, not the site's fault
    elapsed_ms: float = 0.0  # 0 when the result was remembered


class LinkChecker:
    def __init__(self, timeout: float = 6.0, clock=time.monotonic, session: requests.Session | None = None):
        self.timeout = timeout
        self.clock = clock
        self.session = session or requests.Session()
        self._memory: dict[str, tuple[float, LinkStatus]] = {}
        self._lock = threading.Lock()

    def _remembered(self, url: str) -> LinkStatus | None:
        with self._lock:
            entry = self._memory.get(url)
            if entry and self.clock() - entry[0] < MEMORY_SECONDS:
                return entry[1]
        return None

    def _remember(self, url: str, status: LinkStatus) -> LinkStatus:
        if not status.network_failure:
            with self._lock:
                self._memory[url] = (self.clock(), status)
        return status

    def _youtube(self, url: str) -> LinkStatus:
        response = self.session.get("https://www.youtube.com/oembed", timeout=self.timeout,
                                    params={"url": url, "format": "json"})
        if response.status_code == 200:
            return LinkStatus(True, "ok")
        if response.status_code in (401, 403):  # exists, embedding disabled
            return LinkStatus(True, f"ok_blocked_{response.status_code}")
        if response.status_code in (400, 404):
            return LinkStatus(False, "video_removed_or_private")
        return LinkStatus(True, f"ok_unconfirmed_{response.status_code}")

    def _page(self, url: str, want_pdf: bool) -> LinkStatus:
        with self.session.get(url, headers=_BROWSER_HEADERS, timeout=self.timeout, stream=True,
                              allow_redirects=True) as response:
            code = response.status_code
            limit = PDF_READ_BYTES if want_pdf else HTML_READ_BYTES
            body = b""
            try:
                for chunk in response.iter_content(4096):
                    body += chunk
                    if len(body) >= limit or (not want_pdf and b"</title>" in body.lower()):
                        break
            except requests.RequestException:
                pass
            ctype = response.headers.get("content-type", "").casefold()
        text = body.decode("utf-8", errors="replace")
        if code in ALIVE_BUT_BLOCKED:
            return LinkStatus(True, f"ok_blocked_{code}")
        if code in UNOPENABLE:
            if is_lenient_media_url(url) and code in (401, 403):
                return LinkStatus(True, f"ok_blocked_{code}")
            return LinkStatus(False, f"http_{code}")
        if code >= 400:
            return LinkStatus(False, f"http_{code}")
        if page_looks_unopenable(text):
            return LinkStatus(False, "access_denied_page")
        if want_pdf:
            if body.startswith(b"%PDF") or "application/pdf" in ctype:
                return LinkStatus(True, "ok")
            return LinkStatus(False, "not_a_pdf")
        match = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
        title = unescape(match.group(1)).strip() if match else ""
        if title and CHALLENGE.search(title):
            return LinkStatus(True, "ok_blocked_challenge")
        if title and SOFT_404.search(title):
            return LinkStatus(False, "soft_404")
        return LinkStatus(True, "ok")

    def check(self, result: SearchResult) -> LinkStatus:
        url = result.url
        if (remembered := self._remembered(url)) is not None:
            return LinkStatus(remembered.ok, remembered.status, remembered.network_failure, 0.0)
        started = time.perf_counter()
        status = self._check_uncached(result)
        status = LinkStatus(status.ok, status.status, status.network_failure,
                            round((time.perf_counter() - started) * 1000, 1))
        return self._remember(url, status)

    def _check_uncached(self, result: SearchResult) -> LinkStatus:
        url = result.url
        try:
            if is_youtube_url(url):
                status = self._youtube(url)
            else:
                status = self._page(url, result.resource_type == ResourceType.pdf)
        except requests.Timeout:
            status = LinkStatus(False, "timeout", network_failure=False)
        except requests.ConnectionError as exc:
            # DNS failure for one host is the site's problem; it is ours only if every check fails.
            status = LinkStatus(False, f"unreachable_{type(exc).__name__}", network_failure=True)
        except requests.RequestException as exc:
            status = LinkStatus(False, f"request_failed_{type(exc).__name__}")
        except Exception as exc:  # noqa: BLE001 - a checker bug must not drop a good link
            status = LinkStatus(True, f"unchecked_{type(exc).__name__}")
        return status

    def check_all(self, results: list[SearchResult]) -> list[LinkStatus]:
        if not results:
            return []
        with ThreadPoolExecutor(max_workers=min(6, len(results))) as pool:
            return list(pool.map(self.check, results))


_shared: dict[float, LinkChecker] = {}
_shared_lock = threading.Lock()


def shared_checker(timeout: float) -> LinkChecker:
    with _shared_lock:
        if timeout not in _shared:
            _shared[timeout] = LinkChecker(timeout)
        return _shared[timeout]
