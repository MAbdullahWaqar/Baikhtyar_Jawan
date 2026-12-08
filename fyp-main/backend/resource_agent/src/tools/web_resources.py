"""Filter web-search candidates (DDGS by default) and optionally probe public links without redirects to LANs."""
from __future__ import annotations

import hashlib
import ipaddress
import math
import socket
from urllib.parse import urljoin, urlsplit
import requests

from .local_resources import canonical_url, terms, valid_public_url

DOMAIN_TERMS = set("automotive vehicle automobile electrical electricity voltage current resistance "
                   "battery alternator starter relay fuse diode headlamp multimeter circuit wire ignition "
                   "sensor ecu oscilloscope ohm capacitor transistor solenoid charging".split())
BLOCKED_HOSTS = ("amazon.com", "ebay.com", "linkedin.com", "indeed.com", "goodreads.com")


def host_matches(host, domain):
    return host == domain or host.endswith("." + domain)


def check_public_link(url, timeout=6):
    """Bounded GET; validate DNS and each redirect. No private network fetches."""
    try:
        with requests.Session() as session:
            session.trust_env = False
            for _ in range(4):
                if not valid_public_url(url):
                    return False, "invalid_or_private_url"
                parsed = urlsplit(url)
                addresses = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
                if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
                    return False, "nonpublic_address"
                with session.get(url, timeout=timeout, stream=True, allow_redirects=False,
                                 headers={"User-Agent": "ResourceRecommendationAgent/1.0"}) as response:
                    if response.status_code in (301, 302, 303, 307, 308):
                        url = urljoin(url, response.headers.get("Location", ""))
                        continue
                    if response.status_code >= 400:
                        return False, f"http_{response.status_code}"
                    prefix = next(response.iter_content(chunk_size=8192), b"").decode("utf-8", errors="replace").lower()
                    if any(s in prefix for s in ("access denied", "sign in to read", "subscribe to continue", "404 not found")):
                        return False, "blocked_page"
                    return True, "http_ok"
            return False, "redirect_limit"
    except (OSError, ValueError, requests.RequestException):
        return False, "unreachable"


class WebResourceSearch:
    def __init__(self, tavily, config, checker=check_public_link):
        self.tavily, self.config, self.checker = tavily, config, checker

    def search(self, query, anchor):
        try:
            response = self.tavily.search(query, max_results=self.config.candidate_count)
            if response.error:
                return [], "web_search_failed", response.latency_s
            raw = response.as_dicts()
            if not isinstance(raw, list):
                return [], "malformed_web_response", response.latency_s
        except Exception:
            # Third-party search failures are data, never errors propagated to tutoring.
            return [], "web_search_failed", 0.0
        seen, out = set(), []
        wanted = set(terms(anchor))
        for row in raw:
            if not isinstance(row, dict):
                continue
            url = row.get("url")
            key = canonical_url(url) if isinstance(url, str) else ""
            title, text = row.get("title"), row.get("content")
            if not key or key in seen or not isinstance(title, str) or not title.strip() or not isinstance(text, str):
                continue
            host = urlsplit(url).hostname or ""
            if any(host_matches(host, blocked) for blocked in BLOCKED_HOSTS):
                continue
            tokens = set(terms(title + " " + text))
            coverage = len(wanted & tokens) / max(1, len(wanted))
            if coverage < 0.2 or not tokens & DOMAIN_TERMS:
                continue
            if row.get("score") is None:
                # DDGS has no native relevance score; rank on evidence overlap alone.
                score = coverage
            else:
                try:
                    provider_score = float(row["score"])
                except (TypeError, ValueError):
                    continue
                if not math.isfinite(provider_score):
                    continue
                score = 0.7 * coverage + 0.3 * max(0, min(1, provider_score))
            if score < self.config.web_threshold:
                continue
            trusted = any(host_matches(host, d) for d in self.config.preferred_domains)
            accessibility = "not_checked"
            if self.config.verify_web_links:
                ok, accessibility = self.checker(url, self.config.link_timeout)
                if not ok:
                    continue
            seen.add(key)
            out.append({"resource_id": "web_" + hashlib.sha256(key.encode()).hexdigest()[:16],
                        "url": url, "title": title.strip(), "description": text[:1000],
                        "source": host, "origin": "web", "relevance_score": round(score, 5),
                        "authority_score": 0.8 if trusted else 0.0,
                        "accessibility": accessibility, "title_kind": "provided"})
        out.sort(key=lambda r: (-(r["relevance_score"] + 0.04 * bool(r["authority_score"])), r["resource_id"]))
        return out, None, response.latency_s
