"""Offline tests for local-first curriculum + DDGS search. No network unless RUN_LIVE_DDGS=1."""
import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agent.resource_search import find_resources, find_resources_sync
from src.models.resource_search import (ProviderError, ProviderSearchOutcome, ResourceType,
                                        SearchResult, Source)
from src.tools.ddgs_provider import DDGSProvider, DDGSSearchTool, SearchProvider, run_sync
from src.tools.local_resources import LocalResourceIndex
from src.tools.resource_ranking import (dedupe_key, lexical_score, load_alias_groups,
                                        query_concepts)
from src.tools.web_resources import WebResourceSearch
from src.utils.recommendation_config import RecommendationConfig
from src.utils.resource_search_config import ResourceSearchSettings

ALIASES = ROOT / "config/domain_aliases.json"
RELAY_TEXT = "To test a relay, measure coil resistance with a multimeter and check the relay contacts."


def web(title, url, snippet="", provider="ddgs"):
    return SearchResult(title=title, url=url, snippet=snippet, provider=provider,
                        resource_type=ResourceType.webpage, source=Source.web)


class FakeProvider(SearchProvider):
    def __init__(self, results=(), error=None, name="ddgs"):
        self.name, self.results, self.error, self.calls = name, list(results), error, []

    async def search(self, query, limit, language=None, resource_type=ResourceType.any):
        self.calls.append(query)
        return ProviderSearchOutcome(provider=self.name, actual_query=query,
                                     results=[r.model_copy() for r in self.results], error=self.error)


class ResourceSearchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def corpus(self, groups):
        path = self.folder / f"corpus_{len(list(self.folder.iterdir()))}.json"
        path.write_text(json.dumps(groups, ensure_ascii=False), encoding="utf-8")
        return LocalResourceIndex([path])

    def relay_index(self, videos):
        return self.corpus({"Relay testing": [
            {"url": f"https://www.youtube.com/watch?v={vid}", "transcript": RELAY_TEXT} for vid in videos]})

    def settings(self, minimum_count=3):
        return ResourceSearchSettings(local_min_relevance=0.25, local_min_match_count=minimum_count,
                                      alias_file=ALIASES)

    def search(self, query, index, provider, minimum_count=3, **kwargs):
        return asyncio.run(find_resources(query, settings=self.settings(minimum_count), index=index,
                                          provider=provider, **kwargs))

    # 1
    def test_ddgs_rows_map_title_href_body(self):
        rows = [{"title": "Relay tutorial", "href": "https://example.org/relay", "body": "Test a relay"},
                {"title": "Relay video", "href": "https://www.youtube.com/watch?v=abcdefghijk", "body": ""},
                {"title": "Relay notes", "href": "https://example.org/relay.pdf", "body": "PDF"},
                {"title": "No link", "body": "missing href"}]
        results, skipped = DDGSProvider()._normalize(rows, ResourceType.any)
        first = results[0]
        self.assertEqual((first.title, first.url, first.snippet), ("Relay tutorial", "https://example.org/relay", "Test a relay"))
        self.assertEqual((first.provider, first.source), ("ddgs", Source.web))
        self.assertEqual([r.resource_type for r in results], [ResourceType.webpage, ResourceType.video, ResourceType.pdf])
        self.assertIn("heuristic:url_domain", results[1].classification_basis)
        self.assertIn("heuristic:url_extension", results[2].classification_basis)
        self.assertIsNone(first.provider_score)
        self.assertEqual(skipped, 1)

    # 2
    def test_local_only_when_enough_curriculum_matches(self):
        provider = FakeProvider([web("Relay guide", "https://example.org/relay")])
        response = self.search("relay testing", self.relay_index(["aaaaaaaaaa1", "aaaaaaaaaa2", "aaaaaaaaaa3"]), provider)
        self.assertEqual(response.routing_decision, "local_only")
        self.assertEqual(provider.calls, [])
        self.assertEqual(len(response.results), 3)
        self.assertTrue(all(r.source == Source.local and r.relevance_score >= 0.25 for r in response.results))
        self.assertEqual(response.providers_attempted, [])
        self.assertIn("local_catalogue", response.actual_queries)
        self.assertIn("local_search", response.stage_elapsed_ms)

    # 3
    def test_ddgs_supplements_insufficient_local_matches(self):
        provider = FakeProvider([web("Relay testing guide", "https://example.org/relay", "relay coil test")])
        response = self.search("relay testing", self.relay_index(["aaaaaaaaaa1"]), provider)
        self.assertEqual(response.routing_decision, "web_supplement")
        self.assertEqual(provider.calls, ["relay testing"])
        self.assertEqual({r.source for r in response.results}, {Source.local, Source.web})
        self.assertEqual(response.actual_queries["ddgs"], "relay testing")
        self.assertEqual([a.status for a in response.providers_attempted], ["success"])
        self.assertIn("web_search", response.stage_elapsed_ms)

    # 4
    def test_empty_is_not_failure(self):
        from ddgs.exceptions import DDGSException, RatelimitException
        provider = DDGSProvider()
        with patch.object(provider, "_sync_search", side_effect=DDGSException("No results found.")):
            empty = asyncio.run(provider.search("unmatched words", 5))
        self.assertEqual((empty.status, empty.error), ("empty", None))
        with patch.object(provider, "_sync_search", side_effect=RatelimitException("202 Ratelimit")):
            failed = asyncio.run(provider.search("relay", 5))
        self.assertEqual(failed.status, "failure")
        self.assertEqual((failed.error.code, failed.error.retryable, failed.error.provider), ("rate_limited", True, "ddgs"))
        self.assertIsNotNone(failed.error.elapsed_ms)

        response = self.search("relay testing", self.relay_index(["aaaaaaaaaa1"]),
                               FakeProvider(error=ProviderError(provider="ddgs", code="rate_limited", message="x")))
        self.assertEqual(len(response.results), 1)  # local result survives a web failure
        self.assertEqual([e.code for e in response.errors], ["rate_limited"])
        self.assertEqual(response.providers_attempted[0].status, "failure")

    # 5
    def test_timeout_and_connection_errors(self):
        slow = DDGSProvider(overall_deadline_seconds=0.2)
        with patch.object(slow, "_sync_search", side_effect=lambda q, n: time.sleep(1) or []):
            outcome = asyncio.run(slow.search("relay", 5))
        self.assertEqual((outcome.error.code, outcome.error.retryable), ("timeout", True))
        self.assertTrue(any("worker thread" in w for w in outcome.warnings))
        self.assertLess(outcome.elapsed_ms, 900)

        provider = DDGSProvider()
        with patch.object(provider, "_sync_search", side_effect=ConnectionError("network down")):
            outcome = asyncio.run(provider.search("relay", 5))
        self.assertEqual(outcome.error.code, "connection_error")
        with patch.object(provider, "_sync_search", return_value={"not": "a list"}):
            outcome = asyncio.run(provider.search("relay", 5))
        self.assertEqual(outcome.error.code, "invalid_response")

    # 6
    def test_disabled_or_unknown_backend_rejected_before_network(self):
        for backend in ("google", "duckduckgo,bogus", "auto,brave", ""):
            provider = DDGSProvider(backend=backend)
            with patch.object(provider, "_sync_search", side_effect=AssertionError("must not search")):
                outcome = asyncio.run(provider.search("relay", 5))
            self.assertEqual(outcome.error.code, "configuration_error", backend)
            self.assertFalse(outcome.error.retryable)
        provider = DDGSProvider(backend="brave,mojeek")
        with patch.object(provider, "_sync_search", return_value=[]):
            self.assertEqual(asyncio.run(provider.search("relay", 5)).status, "empty")

    # 7
    def test_duplicate_urls_removed_and_local_copy_kept(self):
        index = self.relay_index(["AAAAAAAAAAA"])
        provider = FakeProvider([
            web("Relay testing video", "https://youtube.com/watch?v=AAAAAAAAAAA&utm_source=x", "relay testing"),
            web("Relay testing page", "https://example.com/relay/?utm_source=a", "relay testing"),
            web("Relay testing page again", "HTTPS://EXAMPLE.com/relay#top", "relay testing")])
        response = self.search("relay testing", index, provider)
        keys = [dedupe_key(r.url) for r in response.results]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(len(response.results), 2)
        video = next(r for r in response.results if "youtube" in r.url)
        self.assertEqual(video.source, Source.local)
        self.assertTrue(any("duplicate" in w for w in response.warnings))

    # 8
    def test_distinct_youtube_ids_are_not_merged(self):
        self.assertNotEqual(dedupe_key("https://www.youtube.com/watch?v=AAAAAAAAAAA"),
                            dedupe_key("https://www.youtube.com/watch?v=BBBBBBBBBBB"))
        self.assertEqual(dedupe_key("https://youtu.be/AAAAAAAAAAA"),
                         dedupe_key("https://m.youtube.com/watch?v=AAAAAAAAAAA&t=30"))
        response = self.search("relay testing", self.relay_index(["AAAAAAAAAAA", "BBBBBBBBBBB", "CCCCCCCCCCC"]),
                               FakeProvider())
        self.assertEqual(len(response.results), 3)

    # 9
    def test_urdu_unicode_records(self):
        index = self.corpus({"بیٹری": [{"url": "https://example.pk/battery-ur", "title": "بیٹری کی جانچ",
                                         "description": "ملٹی میٹر سے بیٹری کی جانچ کا طریقہ"}]})
        response = self.search("بیٹری کی جانچ", index, FakeProvider(), minimum_count=1, language="ur")
        self.assertEqual(response.routing_decision, "local_only")
        result = response.results[0]
        self.assertEqual((result.title, result.language), ("بیٹری کی جانچ", "ur"))
        self.assertIn("heuristic:urdu_script", result.classification_basis)
        self.assertTrue(any("Urdu" in w for w in response.warnings))

    # 10
    def test_roman_urdu_aliases_match_english_curriculum(self):
        groups = load_alias_groups(ALIASES)
        concepts = query_concepts("baetree check", groups)
        self.assertEqual(lexical_score(concepts, "Battery check", ""), 0.7)  # title weight only
        self.assertEqual(lexical_score(concepts, "Battery check", "battery check"), 1.0)
        index = self.corpus({"Starter motor testing": [
            {"url": f"https://www.youtube.com/watch?v=SSSSSSSSSS{i}", "transcript": "Starter motor cranking test."}
            for i in range(3)]})
        provider = FakeProvider()
        response = self.search("self motor kharab hai", index, provider, language="roman-ur")
        self.assertEqual(response.routing_decision, "local_only")
        self.assertIn("starter motor", response.actual_queries["local_catalogue"])
        self.assertEqual(provider.calls, [])

    # 11
    def test_ddgs_runs_in_thread_without_blocking_event_loop(self):
        provider = DDGSProvider(overall_deadline_seconds=5)
        rows = [{"title": "Relay", "href": "https://example.org/relay", "body": "relay"}]

        async def scenario():
            ticks = 0

            async def ticker():
                nonlocal ticks
                while True:
                    await asyncio.sleep(0.02)
                    ticks += 1

            task = asyncio.create_task(ticker())
            with patch.object(provider, "_sync_search", side_effect=lambda q, n: time.sleep(0.4) or rows):
                outcome = await provider.search("relay", 5)
            task.cancel()
            return outcome, ticks

        outcome, ticks = asyncio.run(scenario())
        self.assertEqual(outcome.status, "success")
        self.assertGreaterEqual(ticks, 8)

        async def called_from_running_loop():
            return run_sync(asyncio.sleep(0, result="ok"))
        self.assertEqual(asyncio.run(called_from_running_loop()), "ok")

    # 12
    def test_provider_failure_never_falls_back_to_another_provider(self):
        failing = FakeProvider(error=ProviderError(provider="ddgs", code="connection_error", message="down"))
        with patch("src.tools.tavily_tool.TavilySearchTool.search", side_effect=AssertionError("no Tavily")), \
             patch("src.agent.resource_search.DDGSProvider", side_effect=AssertionError("no second provider")):
            response = self.search("relay testing", self.relay_index([]), failing, local_first=False)
        self.assertEqual(response.routing_decision, "web_only")
        self.assertEqual([a.provider for a in response.providers_attempted], ["ddgs"])
        self.assertEqual(len(failing.calls), 1)
        self.assertEqual(response.results, [])
        self.assertEqual(response.errors[0].code, "connection_error")

    def test_invalid_inputs_raise(self):
        index, provider = self.relay_index([]), FakeProvider()
        for kwargs in ({"query": "  "}, {"query": "relay", "limit": 0}, {"query": "relay", "resource_type": "audio"}):
            with self.assertRaises(ValueError):
                self.search(index=index, provider=provider, **kwargs)

    def test_unrelated_web_results_dropped_and_ranking_is_lexical(self):
        provider = FakeProvider([web("Chocolate cake", "https://example.org/cake", "bake"),
                                 web("Relay basics", "https://example.org/basics", "intro"),
                                 web("Relay testing steps", "https://example.org/steps", "relay testing")])
        response = self.search("relay testing", self.relay_index([]), provider)
        self.assertEqual([r.url for r in response.results],
                         ["https://example.org/steps", "https://example.org/basics"])
        # relevance_score is now S(d) = α·SEM + β·BM25F + γ·RRF; the lexical evidence is kept alongside.
        self.assertEqual(response.results[0].score_components["term_coverage"], 1.0)
        self.assertEqual(response.results[0].score_components["bm25f"], 1.0)

    def test_qwen_web_tool_adapter_uses_ddgs_without_fake_scores(self):
        tool = DDGSSearchTool(FakeProvider([web("Battery parasitic draw test", "https://example.org/drain",
                                                "Automotive battery parasitic current draw with a multimeter")]))
        response = tool.search("battery parasitic draw", max_results=3)
        self.assertIsNone(response.error)
        self.assertIsNone(response.as_dicts()[0]["score"])
        hits, error, _ = WebResourceSearch(tool, RecommendationConfig(verify_web_links=False)).search(
            "battery parasitic draw", "battery parasitic current draw")
        self.assertIsNone(error)
        self.assertEqual(hits[0]["url"], "https://example.org/drain")
        failing = DDGSSearchTool(FakeProvider(error=ProviderError(provider="ddgs", code="timeout", message="late")))
        self.assertEqual(failing.search("battery").error, "ddgs_timeout")

    def test_sync_wrapper(self):
        response = find_resources_sync("relay testing", settings=self.settings(1),
                                       index=self.relay_index(["aaaaaaaaaa1"]), provider=FakeProvider())
        self.assertEqual(response.routing_decision, "local_only")


@unittest.skipUnless(os.getenv("RUN_LIVE_DDGS") == "1", "set RUN_LIVE_DDGS=1 for the live DDGS check")
class LiveDDGSTests(unittest.TestCase):
    def test_live_ddgs_search(self):
        outcome = asyncio.run(DDGSProvider.from_settings().search("automotive relay testing multimeter", 5))
        self.assertIn(outcome.status, ("success", "empty"), outcome.error)
        for result in outcome.results:
            self.assertTrue(result.url.startswith("http"))


if __name__ == "__main__":
    unittest.main()
