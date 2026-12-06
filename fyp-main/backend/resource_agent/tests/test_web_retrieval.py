"""Offline tests for the web result cache, the API providers, the retrieval order and DDGS cooldown."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import requests

from src.agent.resource_search import find_resources
from src.models.resource_search import ProviderError, ProviderSearchOutcome, ResourceType, SearchResult, Source
from src.tools.ddgs_provider import DDGSProvider, EngineCooldown, SearchProvider, is_usable_url
from src.tools.local_resources import LocalResourceIndex
from src.tools.web_cache import WebResultCache, normalize_query
from src.tools.web_providers import (SearXNGProvider, TavilyProvider, WebRetrieval, WikipediaProvider,
                                     YouTubeProvider)
from src.tools.tavily_tool import TavilyResult, TavilySearchResponse
from src.utils.resource_search_config import ResourceSearchSettings

ALIASES = ROOT / "config/domain_aliases.json"


def result(title, url, provider="ddgs", rtype=ResourceType.webpage, snippet=""):
    return SearchResult(title=title, url=url, snippet=snippet, provider=provider, resource_type=rtype,
                        source=Source.web)


class FakeProvider(SearchProvider):
    def __init__(self, name, results=(), error=None, configured=True):
        self.name, self.results, self.error, self.configured, self.calls = name, list(results), error, configured, []

    async def search(self, query, limit, language=None, resource_type=ResourceType.any):
        self.calls.append(query)
        error = ProviderError(provider=self.name, code=self.error, message="x") if self.error else None
        return ProviderSearchOutcome(provider=self.name, actual_query=query, error=error,
                                     results=[r.model_copy() for r in self.results])


class FakeResponse:
    def __init__(self, status, payload):
        self.status_code, self.payload = status, payload

    def json(self):
        return self.payload


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class WebCacheTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(tmp.cleanup)
        self.clock = Clock()
        self.cache = WebResultCache(Path(tmp.name) / "cache.sqlite3", ttl_hours=1, clock=self.clock)

    def test_hit_after_put_ignores_case_and_punctuation(self):
        self.cache.put("How does a Relay work?", "en", "any", [result("Relay", "https://e.org/r")], ["tavily"])
        hit = self.cache.get("how does a relay work", "en", "any")
        self.assertIsNotNone(hit)
        results, providers, age = hit
        self.assertEqual((results[0].title, providers, age), ("Relay", ["tavily"], 0))
        self.assertEqual(normalize_query("  Relay,  TEST! "), "relay test")

    def test_language_and_type_are_part_of_the_key(self):
        self.cache.put("relay", "en", "any", [result("Relay", "https://e.org/r")], ["tavily"])
        self.assertIsNone(self.cache.get("relay", "ur", "any"))
        self.assertIsNone(self.cache.get("relay", "en", "video"))

    def test_expired_entries_are_misses_and_removed(self):
        self.cache.put("relay", "en", "any", [result("Relay", "https://e.org/r")], ["tavily"])
        self.clock.now += 3601
        self.assertIsNone(self.cache.get("relay", "en", "any"))
        self.clock.now -= 3601
        self.assertIsNone(self.cache.get("relay", "en", "any"))  # deleted, not just hidden

    def test_empty_results_are_not_stored(self):
        self.cache.put("relay", "en", "any", [], ["ddgs"])
        self.assertIsNone(self.cache.get("relay", "en", "any"))

    def test_purge_expired(self):
        self.cache.put("a", None, "any", [result("A", "https://e.org/a")], ["x"])
        self.clock.now += 7200
        self.cache.put("b", None, "any", [result("B", "https://e.org/b")], ["x"])
        self.assertEqual(self.cache.purge_expired(), 1)


class ProviderTests(unittest.TestCase):
    def test_youtube_without_key_is_unavailable_and_sends_nothing(self):
        with patch("src.tools.web_providers.requests.get") as get:
            outcome = asyncio.run(YouTubeProvider("").search("relay", 3))
        get.assert_not_called()
        self.assertEqual((outcome.error.code, outcome.error.retryable), ("unavailable", False))

    def test_youtube_drops_low_view_videos_and_unescapes_titles(self):
        search = {"items": [
            {"id": {"videoId": "AAAAAAAAAAA"}, "snippet": {"title": "Relay &amp; fuse test",
                                                           "description": "d", "channelTitle": "Shop"}},
            {"id": {"videoId": "BBBBBBBBBBB"}, "snippet": {"title": "Tiny upload", "description": ""}}]}
        stats = {"items": [{"id": "AAAAAAAAAAA", "statistics": {"viewCount": "120000"}},
                           {"id": "BBBBBBBBBBB", "statistics": {"viewCount": "40"}}]}
        with patch("src.tools.web_providers.requests.get",
                   side_effect=[FakeResponse(200, search), FakeResponse(200, stats)]) as get:
            outcome = asyncio.run(YouTubeProvider("k", min_views=5000).search("relay", 5))
        self.assertIsNone(outcome.error)
        self.assertEqual([r.title for r in outcome.results], ["Relay & fuse test"])
        first = outcome.results[0]
        self.assertEqual((first.url, first.resource_type, first.author_or_channel),
                         ("https://www.youtube.com/watch?v=AAAAAAAAAAA", ResourceType.video, "Shop"))
        self.assertEqual(get.call_args_list[0].kwargs["params"]["safeSearch"], "strict")

    def test_youtube_quota_is_rate_limited_and_key_never_in_message(self):
        body = {"error": {"errors": [{"reason": "quotaExceeded"}]}}
        with patch("src.tools.web_providers.requests.get", return_value=FakeResponse(403, body)):
            outcome = asyncio.run(YouTubeProvider("SECRET-KEY").search("relay", 3))
        self.assertEqual(outcome.error.code, "rate_limited")
        self.assertNotIn("SECRET-KEY", outcome.error.message)

    def test_youtube_bad_key_is_configuration_error(self):
        body = {"error": {"errors": [{"reason": "keyInvalid"}]}}
        with patch("src.tools.web_providers.requests.get", return_value=FakeResponse(400, body)):
            outcome = asyncio.run(YouTubeProvider("bad").search("relay", 3))
        self.assertEqual((outcome.error.code, outcome.error.retryable), ("configuration_error", False))

    def test_youtube_timeout_message_hides_url(self):
        with patch("src.tools.web_providers.requests.get",
                   side_effect=requests.Timeout("https://x/?key=SECRET-KEY")):
            outcome = asyncio.run(YouTubeProvider("SECRET-KEY").search("relay", 3))
        self.assertEqual(outcome.error.code, "timeout")
        self.assertNotIn("SECRET", outcome.error.message)

    def test_wikipedia_parses_pages_in_search_order_with_user_agent(self):
        payload = {"query": {"pages": [
            {"index": 2, "title": "Fuse (electrical)", "fullurl": "https://en.wikipedia.org/wiki/Fuse_(electrical)",
             "extract": "A fuse protects a circuit."},
            {"index": 1, "title": "Relay", "fullurl": "https://en.wikipedia.org/wiki/Relay",
             "extract": "A relay is an electrically operated switch."},
            {"index": 3, "title": "Empty", "fullurl": "https://en.wikipedia.org/wiki/Empty", "extract": ""}]}}
        with patch("src.tools.web_providers.requests.get", return_value=FakeResponse(200, payload)) as get:
            outcome = asyncio.run(WikipediaProvider("TestAgent/1.0").search("relay", 5))
        self.assertEqual([r.title for r in outcome.results], ["Relay", "Fuse (electrical)"])
        self.assertEqual(outcome.results[0].resource_type, ResourceType.webpage)
        self.assertEqual(get.call_args.kwargs["headers"]["User-Agent"], "TestAgent/1.0")
        self.assertTrue(get.call_args.args[0].startswith("https://en.wikipedia.org/"))

    def test_wikipedia_uses_urdu_site_for_urdu(self):
        with patch("src.tools.web_providers.requests.get", return_value=FakeResponse(200, {})) as get:
            outcome = asyncio.run(WikipediaProvider("UA").search("ریلے", 3, language="ur"))
        self.assertTrue(get.call_args.args[0].startswith("https://ur.wikipedia.org/"))
        self.assertEqual(outcome.status, "empty")

    def test_wikipedia_429_is_rate_limited(self):
        with patch("src.tools.web_providers.requests.get", return_value=FakeResponse(429, {})):
            outcome = asyncio.run(WikipediaProvider("UA").search("relay", 3))
        self.assertEqual(outcome.error.code, "rate_limited")

    def test_tavily_maps_results_and_errors(self):
        class Tool:
            is_configured = True

            def __init__(self, response):
                self.response = response

            def search(self, query, max_results):
                return self.response

        ok = TavilySearchResponse(query="q", results=[
            TavilyResult(title="Relay basics", url="https://e.org/relay.pdf", content="c", score=0.9, source="e.org"),
            TavilyResult(title="Broken", url="http:///go/x", content="", score=0.1, source="x")])
        outcome = asyncio.run(TavilyProvider("", tool=Tool(ok)).search("relay", 3))
        self.assertEqual([(r.title, r.resource_type) for r in outcome.results], [("Relay basics", ResourceType.pdf)])
        failed = TavilySearchResponse(query="q", error="HTTP 429 Too Many Requests")
        outcome = asyncio.run(TavilyProvider("", tool=Tool(failed)).search("relay", 3))
        self.assertEqual(outcome.error.code, "rate_limited")

    def test_searxng_reports_blocked_engines_instead_of_empty(self):
        payload = {"results": [], "unresponsive_engines": [["google", "Suspended: too many requests"]]}
        with patch("src.tools.web_providers.requests.get", return_value=FakeResponse(200, payload)):
            outcome = asyncio.run(SearXNGProvider("http://localhost:8888").search("relay", 3))
        self.assertEqual(outcome.error.code, "rate_limited")

    def test_searxng_drops_unusable_links(self):
        payload = {"results": [{"title": "Relay", "url": "https://e.org/relay", "content": "c"},
                               {"title": "Bad", "url": "http:///go/1"}]}
        with patch("src.tools.web_providers.requests.get", return_value=FakeResponse(200, payload)):
            outcome = asyncio.run(SearXNGProvider("http://localhost:8888").search("relay", 3))
        self.assertEqual([r.url for r in outcome.results], ["https://e.org/relay"])
        self.assertFalse(is_usable_url("http:///go/1"))


class RetrievalOrderTests(unittest.TestCase):
    def test_fallback_is_skipped_when_apis_fill_the_page(self):
        yt = FakeProvider("youtube", [result("V", "https://www.youtube.com/watch?v=AAAAAAAAAAA", "youtube",
                                             ResourceType.video)])
        wiki = FakeProvider("wikipedia", [result("W", "https://en.wikipedia.org/wiki/Relay", "wikipedia")])
        ddgs = FakeProvider("ddgs", [result("D", "https://e.org/d")])
        outcome = asyncio.run(WebRetrieval([yt, wiki], [ddgs]).search("relay", 2))
        self.assertEqual([r.provider for r in outcome.results], ["youtube", "wikipedia"])
        self.assertEqual(ddgs.calls, [])
        self.assertEqual([c.provider for c in outcome.children], ["youtube", "wikipedia"])

    def test_fallbacks_run_in_order_only_until_enough(self):
        yt = FakeProvider("youtube", error="rate_limited")
        ddgs = FakeProvider("ddgs", [result("D1", "https://e.org/1"), result("D2", "https://e.org/2")])
        searx = FakeProvider("searxng", [result("S", "https://e.org/s")])
        outcome = asyncio.run(WebRetrieval([yt], [ddgs, searx]).search("relay", 2))
        self.assertEqual([r.title for r in outcome.results], ["D1", "D2"])
        self.assertEqual(searx.calls, [])
        self.assertIsNone(outcome.error)

    def test_unconfigured_providers_are_skipped_with_a_warning(self):
        yt = FakeProvider("youtube", configured=False)
        ddgs = FakeProvider("ddgs", [result("D", "https://e.org/d")])
        outcome = asyncio.run(WebRetrieval([yt], [ddgs]).search("relay", 1))
        self.assertEqual(yt.calls, [])
        self.assertIn("youtube skipped: not configured.", outcome.warnings)

    def test_every_provider_failing_is_one_error(self):
        outcome = asyncio.run(WebRetrieval([FakeProvider("tavily", error="rate_limited")],
                                           [FakeProvider("ddgs", error="timeout")]).search("relay", 3))
        self.assertEqual(outcome.error.provider, "web")
        self.assertIn("tavily=rate_limited", outcome.error.message)
        self.assertIn("ddgs=timeout", outcome.error.message)

    def test_resource_type_picks_providers(self):
        yt = YouTubeProvider("k")
        wiki = WikipediaProvider("UA")
        self.assertTrue(WebRetrieval._suits(yt, ResourceType.video))
        self.assertFalse(WebRetrieval._suits(yt, ResourceType.pdf))
        self.assertFalse(WebRetrieval._suits(wiki, ResourceType.pdf))
        self.assertTrue(WebRetrieval._suits(wiki, ResourceType.any))

    def test_typed_request_drops_other_types(self):
        tavily = FakeProvider("tavily", [result("Doc", "https://e.org/a.pdf", "tavily", ResourceType.pdf),
                                         result("Page", "https://e.org/a", "tavily")])
        outcome = asyncio.run(WebRetrieval([tavily], []).search("relay", 3, resource_type=ResourceType.pdf))
        self.assertEqual([r.title for r in outcome.results], ["Doc"])

    def test_interleaves_providers(self):
        a = FakeProvider("tavily", [result("T1", "https://e.org/t1"), result("T2", "https://e.org/t2")])
        b = FakeProvider("wikipedia", [result("W1", "https://en.wikipedia.org/wiki/W1")])
        outcome = asyncio.run(WebRetrieval([a, b], []).search("relay", 3))
        self.assertEqual([r.title for r in outcome.results], ["T1", "W1", "T2"])


class FindResourcesCacheTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        corpus = folder / "corpus.json"
        corpus.write_text(json.dumps({"Unrelated": [{"url": "https://www.youtube.com/watch?v=ZZZZZZZZZZZ",
                                                     "transcript": "Paint and body work."}]}))
        self.index = LocalResourceIndex([corpus])
        self.cache = WebResultCache(folder / "cache.sqlite3")
        self.settings = ResourceSearchSettings(alias_file=ALIASES)

    def run_search(self, provider):
        return asyncio.run(find_resources("relay testing", settings=self.settings, index=self.index,
                                          provider=provider, cache=self.cache))

    def test_second_search_is_served_from_cache(self):
        web = FakeProvider("tavily", [result("Relay testing guide", "https://e.org/relay", "tavily")])
        first = self.run_search(web)
        second = self.run_search(web)
        self.assertEqual(len(web.calls), 1)
        self.assertEqual([r.url for r in first.results], [r.url for r in second.results])
        self.assertEqual(second.providers_attempted[-1].provider, "web_cache")
        self.assertIn("web_cache_lookup", second.stage_elapsed_ms)
        self.assertTrue(any("served from cache" in w for w in second.warnings))

    def test_failures_are_not_cached(self):
        failing = FakeProvider("tavily", error="rate_limited")
        self.run_search(failing)
        self.run_search(failing)
        self.assertEqual(len(failing.calls), 2)

    def test_chain_children_become_attempts_and_errors(self):
        chain = WebRetrieval([FakeProvider("youtube", error="rate_limited"),
                              FakeProvider("wikipedia", [result("Relay testing", "https://en.wikipedia.org/wiki/Relay",
                                                                "wikipedia")])], [])
        response = self.run_search(chain)
        self.assertEqual([a.provider for a in response.providers_attempted], ["youtube", "wikipedia"])
        self.assertEqual([e.provider for e in response.errors], ["youtube"])
        self.assertIn("wikipedia", response.actual_queries)

    def test_explicit_provider_without_cache_does_not_use_shared_cache(self):
        web = FakeProvider("ddgs", [result("Relay testing", "https://e.org/relay")])
        settings = ResourceSearchSettings(alias_file=ALIASES, web_cache_enabled=True,
                                          web_cache_path=Path(self.cache.path).with_name("shared.sqlite3"))
        for _ in range(2):
            asyncio.run(find_resources("relay testing", settings=settings, index=self.index, provider=web))
        self.assertEqual(len(web.calls), 2)


class CooldownTests(unittest.TestCase):
    def test_block_and_challenge_pause_engines_and_200_clears(self):
        clock = Clock()
        cooldown = EngineCooldown(block_seconds=60, challenge_seconds=600, clock=clock)
        cooldown.update({"brave": [429], "duckduckgo": [202], "yahoo": ["temporary_error"]})
        self.assertEqual(set(cooldown.suspended()), {"brave", "duckduckgo"})
        clock.now += 61
        self.assertEqual(set(cooldown.suspended()), {"duckduckgo"})
        cooldown.update({"duckduckgo": [200]})
        self.assertEqual(cooldown.suspended(), {})

    def test_every_web_engine_cooling_returns_rate_limited_without_network(self):
        cooldown = EngineCooldown()
        provider = DDGSProvider(backend="brave", cooldown=cooldown)
        cooldown.update({"brave": [403]})
        with patch.object(DDGSProvider, "_sync_search", side_effect=AssertionError("network used")):
            outcome = asyncio.run(provider.search("relay", 3))
        self.assertEqual(outcome.error.code, "rate_limited")

    def test_all_engines_blocked_detection(self):
        self.assertTrue(DDGSProvider.all_engines_blocked({"brave": [429], "duckduckgo": [202]}))
        self.assertFalse(DDGSProvider.all_engines_blocked({"brave": [429], "yahoo": [200]}))
        self.assertFalse(DDGSProvider.all_engines_blocked({}))


class YahooParserTests(unittest.TestCase):
    def test_both_layouts(self):
        try:
            from lxml import html as lxml_html
        except ImportError:
            self.skipTest("lxml not installed")
        from src.tools.ddgs_provider import parse_yahoo_results
        page = """<html><body>
          <div class="relsrch"><div class="compTitle"><a href="https://e.org/a" aria-label="Relay A">x</a></div>
            <div class="compText">Body A</div></div>
          <section class="algo-sr"><div class="compTitle"><a href="https://e.org/b"><h3>Relay B</h3></a></div>
            <div class="compText">Body B</div></section>
        </body></html>"""
        rows = parse_yahoo_results(lxml_html.fromstring(page))
        self.assertEqual(rows, [("Relay A", "https://e.org/a", "Body A"), ("Relay B", "https://e.org/b", "Body B")])


if __name__ == "__main__":
    unittest.main()
