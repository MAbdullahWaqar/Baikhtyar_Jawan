"""Offline tests for ⑤ merge, ⑥ filter, ⑦ hybrid rank, ⑧ diverse selection and ⑨ link check."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import requests

from src.agent.resource_search import find_resources
from src.models.resource_search import ProviderSearchOutcome, ResourceType, SearchResult, Source
from src.tools.ddgs_provider import SearchProvider
from src.tools.hybrid_ranking import Candidate, bm25f, hybrid_rank, rrf
from src.tools.link_check import LinkChecker
from src.tools.local_resources import LocalResourceIndex
from src.tools.resource_ranking import load_alias_groups, query_concepts
from src.tools.resource_selection import apply_level, level_adjustment, select
from src.tools.result_filters import filter_results, removal_reason
from src.tools.web_cache import WebResultCache
from src.utils.resource_search_config import ResourceSearchSettings

ALIASES = ROOT / "config/domain_aliases.json"


def res(title, url, provider="tavily", rtype=None, snippet="", source=Source.web, language="unknown"):
    if rtype is None:
        rtype = (ResourceType.video if "youtube.com" in url else
                 ResourceType.pdf if url.endswith(".pdf") else ResourceType.webpage)
    return SearchResult(title=title, url=url, snippet=snippet, provider=provider, resource_type=rtype,
                        source=source, language=language)


def concepts(query):
    return query_concepts(query, load_alias_groups(ALIASES))


class FakeScorer:
    unavailable_reason = None

    def __init__(self, values):
        self.values = values

    def similarities(self, query, texts):
        return [self.values.get(t.split(".")[0], 0.0) for t in texts]


class MissingScorer:
    unavailable_reason = "embedding model not available locally (OSError)"

    def similarities(self, query, texts):
        return None


class FilterTests(unittest.TestCase):
    def test_reasons(self):
        cases = {
            "https://www.facebook.com/groups/cars/posts/1": "social_media",
            "https://x.com/someone/status/1": "social_media",
            "https://www.scribd.com/document/1/relay": "document_mirror",
            "https://www.amazon.com/relay-book/dp/1": "shop_page",
            "https://www.linkedin.com/in/someone": "cv_or_profile",
            "https://www.chegg.com/homework-help/relay": "answers_or_marketplace",
            "http:///go/redirect": "unusable_url",
        }
        for url, reason in cases.items():
            self.assertEqual(removal_reason(res("Relay testing", url)), reason, url)

    def test_hosts_match_whole_labels_only(self):
        self.assertIsNone(removal_reason(res("Relay testing", "https://www.fox.com/relay")))
        self.assertIsNone(removal_reason(res("Relay testing", "https://en.wikipedia.org/wiki/Relay")))

    def test_help_requests_and_wrong_language(self):
        self.assertEqual(removal_reason(res("Can anyone recommend a relay book?", "https://e.org/q")),
                         "request_not_resource")
        urdu = res("ریلے کی جانچ", "https://e.org/ur", language="ur")
        self.assertEqual(removal_reason(urdu, "en"), "wrong_language")
        self.assertIsNone(removal_reason(urdu, "ur"))
        self.assertIsNone(removal_reason(urdu, "roman-ur"))

    def test_local_catalogue_is_trusted(self):
        local = res("Relay", "https://www.youtube.com/watch?v=AAAAAAAAAAA", provider="local_catalogue",
                    source=Source.local)
        kept, removed = filter_results([local, res("Relay", "https://www.reddit.com/r/cars/1")])
        self.assertEqual(kept, [local])
        self.assertEqual(removed[0].reason, "social_media")


class RankingTests(unittest.TestCase):
    def test_bm25f_weights_title_over_snippet(self):
        cands = [Candidate(res("Notes", "https://e.org/a", snippet="relay testing guide")),
                 Candidate(res("Relay testing", "https://e.org/b", snippet="notes"))]
        scores = bm25f(concepts("relay testing"), cands)
        self.assertEqual(scores[1], 1.0)
        self.assertLess(scores[0], scores[1])

    def test_bm25f_counts_alias_variants_as_one_concept(self):
        cands = [Candidate(res("Battery charging", "https://e.org/a")),
                 Candidate(res("Paint booth", "https://e.org/b"))]
        scores = bm25f(concepts("battery charging"), cands)
        self.assertEqual(scores, [1.0, 0.0])

    def test_rrf_rewards_agreement_between_sources(self):
        both = Candidate(res("A", "https://e.org/a"), [("tavily", 2), ("ddgs", 2)])
        one = Candidate(res("B", "https://e.org/b"), [("tavily", 1)])
        self.assertEqual(rrf([both, one])[0], 1.0)
        self.assertLess(rrf([both, one])[1], 1.0)

    def test_score_formula_and_components(self):
        cands = [Candidate(res("Relay testing", "https://e.org/a"), [("tavily", 1)]),
                 Candidate(res("Relay basics", "https://e.org/b"), [("tavily", 2)])]
        out = hybrid_rank("relay testing", concepts("relay testing"), cands, alpha=0.5, beta=0.3, gamma=0.2,
                          scorer=FakeScorer({"Relay testing": 0.8, "Relay basics": 0.6}))
        top = out.ranked[0]
        c = top.score_components
        self.assertTrue(out.semantic_used)
        self.assertAlmostEqual(top.relevance_score, 0.5 * c["sem"] + 0.3 * c["bm25f"] + 0.2 * c["rrf"], places=3)

    def test_semantic_rescues_synonym_but_not_noise(self):
        cands = [Candidate(res("Starter motor fault finding", "https://e.org/a"), [("tavily", 1)]),
                 Candidate(res("Chocolate cake", "https://e.org/b"), [("tavily", 2)])]
        out = hybrid_rank("cranking problem", concepts("cranking problem"), cands, alpha=0.5, beta=0.3,
                          gamma=0.2, scorer=FakeScorer({"Starter motor fault finding": 0.62, "Chocolate cake": 0.05}))
        self.assertEqual([r.title for r in out.ranked], ["Starter motor fault finding"])
        self.assertEqual(out.dropped_unrelated, 1)

    def test_missing_model_rescales_weights(self):
        cands = [Candidate(res("Relay testing", "https://e.org/a"), [("tavily", 1)])]
        out = hybrid_rank("relay testing", concepts("relay testing"), cands, alpha=0.5, beta=0.3, gamma=0.2,
                          scorer=MissingScorer())
        self.assertFalse(out.semantic_used)
        self.assertIn("SEM skipped", out.note)
        self.assertEqual(out.ranked[0].relevance_score, 1.0)

    def test_local_wins_ties(self):
        local = res("Relay testing", "https://www.youtube.com/watch?v=AAAAAAAAAAA", "local_catalogue",
                    source=Source.local)
        web = res("Relay testing", "https://e.org/a")
        out = hybrid_rank("relay testing", concepts("relay testing"),
                          [Candidate(web, [("tavily", 1)]), Candidate(local, [("local_catalogue", 1)])],
                          alpha=0, beta=0.3, gamma=0.2)
        self.assertEqual(out.ranked[0].source, Source.local)


class SelectionTests(unittest.TestCase):
    def scored(self, title, url, score):
        r = res(title, url)
        r.relevance_score, r.score_components = score, {}
        return r

    def test_one_of_each_type_then_fill(self):
        ranked = [self.scored("V1", "https://www.youtube.com/watch?v=AAAAAAAAAAA", 0.9),
                  self.scored("V2", "https://www.youtube.com/watch?v=BBBBBBBBBBB", 0.85),
                  self.scored("A1", "https://e.org/a", 0.7),
                  self.scored("P1", "https://e.org/p.pdf", 0.6)]
        chosen = select(ranked, 3, diverse=True).chosen
        self.assertEqual([r.title for r in chosen], ["V1", "A1", "P1"])
        self.assertEqual([r.title for r in select(ranked, 4, diverse=True).chosen], ["V1", "V2", "A1", "P1"])

    def test_weak_type_is_not_forced_in(self):
        ranked = [self.scored("V1", "https://www.youtube.com/watch?v=AAAAAAAAAAA", 0.9),
                  self.scored("A1", "https://e.org/a", 0.8),
                  self.scored("P1", "https://e.org/p.pdf", 0.2)]
        selection = select(ranked, 2, diverse=True)
        self.assertEqual([r.title for r in selection.chosen], ["V1", "A1"])
        self.assertEqual(selection.missing, ["pdf"])

    def test_level_adjustment(self):
        basic = res("Relay basics explained", "https://e.org/basics")
        paper = res("Relay modeling: a review", "https://www.ijert.org/relay.pdf")
        hands_on = res("Relay testing and troubleshooting", "https://e.org/test")
        self.assertGreater(level_adjustment(basic, "beginner"), 0)
        self.assertLess(level_adjustment(paper, "beginner"), 0)
        self.assertGreater(level_adjustment(hands_on, "advanced"), 0)
        self.assertLess(level_adjustment(basic, "advanced"), 0)
        self.assertEqual(level_adjustment(basic, None), 0)

    def test_apply_level_reorders(self):
        paper = self.scored("Relay modeling: a review", "https://e.org/p", 0.80)
        guide = self.scored("Relay guide for beginners", "https://e.org/g", 0.75)
        self.assertEqual([r.title for r in apply_level([paper, guide], "beginner")],
                         ["Relay guide for beginners", "Relay modeling: a review"])
        self.assertEqual(guide.score_components["level_adjustment"], 0.08)


class FakeHTTP:
    def __init__(self, pages):
        self.pages = pages  # url -> (status, content-type, body) or an exception

    def get(self, url, **kwargs):
        if "oembed" in url:
            url = kwargs["params"]["url"]
        value = self.pages[url]
        if isinstance(value, Exception):
            raise value
        return FakeResponse(*value)


class FakeResponse:
    def __init__(self, status, ctype, body):
        self.status_code, self.headers, self.body = status, {"content-type": ctype}, body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def iter_content(self, size):
        yield self.body


class LinkCheckTests(unittest.TestCase):
    def check(self, pages, result):
        return LinkChecker(session=FakeHTTP(pages)).check(result)

    def test_statuses(self):
        html_ok = (200, "text/html", b"<html><title>Relay testing</title>")
        cases = [
            (res("A", "https://e.org/a"), html_ok, True, "ok"),
            (res("A", "https://e.org/a"), (404, "text/html", b""), False, "http_404"),
            (res("A", "https://e.org/a"), (403, "text/html", b""), False, "http_403"),
            (res("A", "https://e.org/a"), (202, "text/html", b""), True, "ok_blocked_202"),
            (res("A", "https://e.org/a"), (200, "text/html", b"<title>Page Not Found</title>"), False, "soft_404"),
            (res("A", "https://e.org/a"), (200, "text/html", b"<title>Just a moment...</title>"), True,
             "ok_blocked_challenge"),
            (res("A", "https://e.org/a"), (200, "text/html", b"<h1>Access Denied</h1>"), False, "access_denied_page"),
            (res("P", "https://e.org/p.pdf"), (200, "application/octet-stream", b"%PDF-1.7"), True, "ok"),
            (res("P", "https://e.org/p.pdf"), (200, "text/html", b"<html>login</html>"), False, "not_a_pdf"),
            (res("V", "https://www.youtube.com/watch?v=AAAAAAAAAAA"), (404, "text/html", b""), False,
             "video_removed_or_private"),
            (res("V", "https://www.youtube.com/watch?v=AAAAAAAAAAA"), (401, "text/html", b""), True, "ok_blocked_401"),
        ]
        for result, page, ok, status in cases:
            got = self.check({result.url: page}, result)
            self.assertEqual((got.ok, got.status), (ok, status), (result.url, page[:2]))

    def test_timeout_and_connection_failures(self):
        r = res("A", "https://e.org/a")
        self.assertEqual(self.check({r.url: requests.Timeout()}, r).status, "timeout")
        failure = self.check({r.url: requests.ConnectionError()}, r)
        self.assertTrue(failure.network_failure)

    def test_results_are_remembered(self):
        r = res("A", "https://e.org/a")
        http = FakeHTTP({r.url: (200, "text/html", b"<title>A</title>")})
        checker = LinkChecker(session=http)
        checker.check(r)
        http.pages[r.url] = (404, "text/html", b"")
        self.assertTrue(checker.check(r).ok)


class FakeProvider(SearchProvider):
    def __init__(self, by_type):
        self.name, self.by_type, self.calls = "tavily", by_type, []

    async def search(self, query, limit, language=None, resource_type=ResourceType.any):
        self.calls.append((query, resource_type))
        rows = self.by_type.get(resource_type, [])
        return ProviderSearchOutcome(provider=self.name, actual_query=query, results=[r.model_copy() for r in rows])


class StubChecker:
    def __init__(self, dead=()):
        self.dead, self.checked = set(dead), []

    def check_all(self, results):
        from src.tools.link_check import LinkStatus
        self.checked += [r.url for r in results]
        return [LinkStatus(r.url not in self.dead, "http_404" if r.url in self.dead else "ok") for r in results]


class EndToEndTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        corpus = self.folder / "corpus.json"
        corpus.write_text(json.dumps({"Relay testing": [
            {"url": f"https://www.youtube.com/watch?v={c * 11}",
             "transcript": "To test a relay, measure coil resistance and check the relay contacts."}
            for c in "ABC"]}))
        self.index = LocalResourceIndex([corpus])

    def settings(self, **kw):
        return ResourceSearchSettings(alias_file=ALIASES, diversity_enabled=True, **kw)

    def run_search(self, provider, **kw):
        return asyncio.run(find_resources("relay testing", limit=3, settings=kw.pop("settings", self.settings()),
                                          index=self.index, provider=provider, **kw))

    def test_local_videos_plus_web_article_and_typed_pdf_search(self):
        provider = FakeProvider({
            ResourceType.any: [res("Relay testing guide", "https://e.org/relay")],
            ResourceType.pdf: [res("Relay testing manual", "https://e.org/relay.pdf")],
        })
        response = self.run_search(provider)
        self.assertEqual(response.routing_decision, "web_supplement")
        self.assertIn("none of type article/pdf", response.routing_reason)
        self.assertEqual(sorted(r.resource_type.value for r in response.results), ["pdf", "video", "webpage"])
        self.assertEqual(provider.calls, [("relay testing", ResourceType.any),
                                          ("relay testing filetype:pdf", ResourceType.pdf)])
        self.assertTrue(all(r.recommendation_reason for r in response.results))

    def test_dead_link_is_replaced_by_same_type(self):
        provider = FakeProvider({ResourceType.any: [
            res("Relay testing guide", "https://e.org/dead"), res("Relay testing notes", "https://e.org/alive"),
            res("Relay testing manual", "https://e.org/relay.pdf")]})
        checker = StubChecker(dead={"https://e.org/dead"})
        response = self.run_search(provider, settings=self.settings(verify_links=True), link_checker=checker)
        urls = [r.url for r in response.results]
        self.assertNotIn("https://e.org/dead", urls)
        self.assertIn("https://e.org/alive", urls)
        self.assertIn("https://e.org/dead", checker.checked)
        self.assertTrue(all(r.link_status == "ok" for r in response.results))
        self.assertTrue(any("did not open" in w for w in response.warnings))

    def test_dead_links_are_not_cached(self):
        provider = FakeProvider({ResourceType.any: [
            res("Relay testing guide", "https://e.org/dead"), res("Relay testing notes", "https://e.org/alive"),
            res("Relay testing manual", "https://e.org/relay.pdf")]})
        cache = WebResultCache(self.folder / "cache.sqlite3")
        self.run_search(provider, settings=self.settings(verify_links=True), cache=cache,
                        link_checker=StubChecker(dead={"https://e.org/dead"}))
        cached, _, _ = cache.get("relay testing", None, "any")
        self.assertEqual([r.url for r in cached], ["https://e.org/alive", "https://e.org/relay.pdf"])

    def test_filtered_results_never_selected(self):
        provider = FakeProvider({ResourceType.any: [res("Relay testing", "https://www.reddit.com/r/cars/1"),
                                                    res("Relay testing guide", "https://e.org/relay")]})
        response = self.run_search(provider)
        self.assertNotIn("https://www.reddit.com/r/cars/1", [r.url for r in response.results])
        self.assertTrue(any("social_media=1" in w for w in response.warnings))

    def test_level_changes_choice(self):
        provider = FakeProvider({ResourceType.any: [
            res("Relay testing: modeling and optimization", "https://e.org/paper", snippet="relay testing"),
            res("Relay testing explained for beginners", "https://e.org/guide")]})
        settings = ResourceSearchSettings(alias_file=ALIASES, diversity_enabled=True, local_min_match_count=1)
        response = asyncio.run(find_resources("relay testing", limit=3, settings=settings, index=self.index,
                                              provider=provider, local_first=False, skill_level="beginner"))
        articles = [r.url for r in response.results if r.resource_type == ResourceType.webpage]
        self.assertEqual(articles[0], "https://e.org/guide")


if __name__ == "__main__":
    unittest.main()
