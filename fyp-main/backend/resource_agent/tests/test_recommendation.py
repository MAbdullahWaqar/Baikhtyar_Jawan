"""Offline behavior tests. Fixtures and temporary files stay in this directory."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agent.recommendation_agent import RecommendationAgent, parse_action, action_schema
from src.agent.resource_agent import ResourceAgent, AgentResult
from src.llm.llama_cpp_client import LLMResponse
from src.llm.ollama_client import OllamaClient, QwenError
from src.tools.local_resources import LocalResourceIndex, canonical_url
from src.tools.tavily_tool import TavilySearchResponse, TavilyResult
from src.tools.web_resources import WebResourceSearch
from src.utils.config import Config
from src.utils.recommendation_config import RecommendationConfig


URL = "https://www.youtube.com/watch?v=abcdefghijk"
TEXT = "A parasitic current draw test measures battery discharge overnight while parked. Use an ammeter to locate the drain."


class ScriptedModel:
    def __init__(self, actions):
        self.actions = iter(actions)
        self.payloads = []

    def chat(self, messages, schema):
        payload = json.loads(messages[-1]["content"])
        self.payloads.append(payload)
        action = next(self.actions)
        if callable(action):
            action = action(payload)
        if isinstance(action, Exception):
            raise action
        return LLMResponse(json.dumps(action) if isinstance(action, dict) else action, 0.01)


def first(query="battery parasitic current draw", translation="battery parasitic current draw"):
    return {"action": "search_local", "query": query, "translation": translation}


def finish_first(payload):
    hits = [r for r in payload["candidates"] if r["qualifies"]]
    return {"action": "finish", "resource_ids": [hits[0]["resource_id"]] if hits else []}


class RecommendationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.path = self.folder / "resources.json"
        self.path.write_text(json.dumps({"Battery drain": [{"url": URL, "transcript": TEXT, "docId": "doc-1", "chunkId": "chunk-1"}]}))
        self.cfg = RecommendationConfig(data_paths=[str(self.folder)], verify_web_links=False)
        self.tavily = Mock()
        self.tavily.search.return_value = TavilySearchResponse("", [])

    def agent(self, actions, index=None):
        return RecommendationAgent(self.cfg, ScriptedModel(actions), self.tavily,
                                   index=index or LocalResourceIndex([self.folder]))

    def test_local_relevant_and_no_tavily(self):
        before = self.path.read_bytes()
        result = self.agent([first(), finish_first]).run("battery parasitic current draw")
        self.assertEqual(result.package.status, "success")
        r = result.package.resources[0]
        self.assertEqual(r.url, URL)
        self.assertEqual(r.origin, "local")
        self.assertEqual(r.title_kind, "topic_label")
        self.assertIn("doc-1", r.document_refs)
        self.assertGreaterEqual(r.relevance_score, self.cfg.local_threshold)
        self.assertTrue(r.description)
        self.assertFalse(result.package.web_fallback_used)
        self.tavily.search.assert_not_called()
        self.assertEqual(before, self.path.read_bytes())

    def test_semantic_reformulation_without_exact_query_keywords(self):
        original = "My car goes flat every night while parked"
        result = self.agent([first(translation="The car battery goes flat overnight while parked"), finish_first]).run(original)
        self.assertEqual(result.package.status, "success")
        self.assertEqual(result.package.student_query, original)
        self.assertIn("battery", result.package.translated_query)
        self.tavily.search.assert_not_called()

    def test_synonym_retrieval(self):
        self.path.write_text(json.dumps({"Electrical": [{"url": URL, "transcript": "Measure voltage drop across the earth wire under load."}]}))
        hits = LocalResourceIndex([self.folder]).search("potential difference ground cable")
        self.assertTrue(hits)
        self.assertEqual(hits[0]["url"], URL)
        self.assertGreaterEqual(hits[0]["relevance_score"], self.cfg.local_threshold)

    def test_current_leak_retrieves_parasitic_drain_procedure(self):
        wrong = "https://youtube.com/watch?v=lmnopqrstuv"
        self.path.write_text(json.dumps({"Tutorials": [
            {"url": URL, "transcript": "Test a battery parasitic current draw overnight. Locate battery drain using an ammeter and pull fuses."},
            {"url": wrong, "transcript": "Build a humidity sensor with WiFi. I did not want my car battery to go flat. This USB gadget measures current."}]}))
        hits = LocalResourceIndex([self.folder]).search("battery parasitic current draw testing",
                anchor="The car battery goes flat overnight. How do I check current leak?")
        self.assertEqual(hits[0]["url"], URL)
        self.assertGreaterEqual(hits[0]["relevance_score"], self.cfg.local_threshold)

    def test_multilingual_query_is_given_to_model_unchanged(self):
        for query in ("گاڑی کی بیٹری رات کو بیٹھ جاتی ہے", "gari ki battery raat ko baith jati hai", "Battery رات کو dead ho jati hai"):
            agent = self.agent([first(), finish_first])
            result = agent.run(query)
            self.assertEqual(agent.llm.payloads[0]["learner_query"], query)
            self.assertEqual(result.package.status, "success")

    def test_untranslated_query_retried_before_search(self):
        for query in ("گاڑی کی بیٹری بیٹھ جاتی ہے", "gari ki battery baith jati hai"):
            agent = self.agent([first(translation=query), first(), finish_first])
            result = agent.run(query)
            self.assertEqual(result.package.status, "success")
            self.assertEqual(result.state.search_calls, 1)
            self.assertEqual(result.trajectory[0]["validation_error"], "english_translation_required")
            self.tavily.search.assert_not_called()

    def test_action_schema_requires_fields_and_respects_available_tools(self):
        schema = action_schema(False, 3)
        for branch in schema["oneOf"]:
            name = branch["properties"]["action"]["enum"][0]
            required = "resource_ids" if name == "finish" else "resource_id" if name == "inspect_resource" else "query"
            self.assertIn(required, branch["required"])
        restricted = action_schema(False, 3, allowed=["finish"])
        self.assertEqual(restricted["properties"]["action"]["enum"], ["finish"])

    def test_no_local_invokes_tavily(self):
        self.tavily.search.return_value = TavilySearchResponse("", [TavilyResult(
            "Automotive oscilloscope CAN bus tutorial", "https://www.picoauto.com/library/can-bus",
            "An automotive oscilloscope captures CAN bus signals and voltage waveforms.", 0.95, "picoauto.com")])
        result = self.agent([first("oscilloscope CAN bus", "oscilloscope CAN bus"),
                             {"action": "search_web", "query": "oscilloscope CAN bus tutorial"}, finish_first]).run("oscilloscope CAN bus")
        self.assertEqual(result.package.status, "success")
        self.assertEqual(result.package.resources[0].origin, "web")
        self.assertTrue(result.package.web_fallback_used)
        self.assertEqual(self.tavily.search.call_count, 1)

    def test_tavily_api_error_graceful(self):
        self.tavily.search.side_effect = RuntimeError("secret must not appear in output")
        result = self.agent([first("oscilloscope CAN bus", "oscilloscope CAN bus"),
                             {"action": "search_web", "query": "CAN bus"}, finish_first]).run("CAN bus")
        self.assertEqual(result.package.status, "no_results")
        self.assertIn("web_search_failed", result.package.diagnostics)
        self.assertNotIn("secret", json.dumps(result.to_log_record()))

    def test_tavily_error_response_graceful(self):
        self.tavily.search.return_value = TavilySearchResponse("", error="401 invalid key")
        result = self.agent([first("CAN bus", "CAN bus"), {"action": "search_web", "query": "CAN bus"}, finish_first]).run("CAN bus")
        self.assertEqual(result.package.status, "no_results")

    def test_no_results_from_either_source(self):
        result = self.agent([first("oscilloscope CAN bus", "oscilloscope CAN bus"),
                             {"action": "search_web", "query": "CAN bus"}, finish_first]).run("CAN bus")
        self.assertEqual(result.package.status, "no_results")
        self.assertEqual(result.package.resources, [])

    def test_duplicate_urls_canonicalized(self):
        rows = [{"url": url, "transcript": TEXT, "docId": str(i)} for i, url in enumerate([
            URL, URL + "&t=10&utm_source=x", "https://youtu.be/abcdefghijk?t=20", "https://youtube.com/shorts/abcdefghijk"])]
        self.path.write_text(json.dumps({"Battery drain": rows}))
        index = LocalResourceIndex([self.folder])
        self.assertEqual(len(index.resources), 1)
        self.assertEqual(len(index.search("battery parasitic draw")), 1)
        self.assertEqual(len(next(iter(index.resources.values())).document_refs), 4)

    def test_missing_and_malformed_entries(self):
        self.path.write_text(json.dumps({"topic": [None, "bad", {}, {"url": URL},
            {"url": URL, "transcript": 12}, {"url": "javascript:bad", "transcript": TEXT},
            {"url": URL, "transcript": TEXT}], "bad_rows": "oops"}))
        (self.folder / "broken.json").write_text("{bad")
        index = LocalResourceIndex([self.folder, self.folder / "missing"])
        self.assertEqual(len(index.resources), 1)
        self.assertGreaterEqual(index.skipped_entries, 6)
        self.assertTrue(any("missing_resource_path" in s for s in index.diagnostics))
        self.assertTrue(any("unreadable_resource_file" in s for s in index.diagnostics))

    def test_forbidden_web_request_blocked_even_if_model_asks(self):
        agent = self.agent([first(), {"action": "search_web", "query": "battery"}, finish_first])
        result = agent.run("battery parasitic current draw")
        self.assertEqual(result.package.status, "success")
        self.assertIn("web_forbidden", result.trajectory[1]["observation"]["error"])
        self.tavily.search.assert_not_called()

    def test_fabricated_resource_id_cannot_reach_output(self):
        result = self.agent([first(), {"action": "finish", "resource_ids": ["invented"]}, finish_first]).run("battery parasitic current draw")
        self.assertEqual(result.package.status, "success")
        self.assertIn("unknown_or_below_threshold_resource", result.trajectory[1]["observation"]["error"])
        self.assertEqual(result.package.resources[0].url, URL)

    def test_duplicate_json_keys_rejected(self):
        with self.assertRaises(ValueError):
            parse_action('{"action":"search_local","action":"search_web","query":"battery","translation":"battery"}', True, 3)

    def test_missing_reason_allowed(self):
        action = parse_action('{"action":"finish","resource_ids":[]}', False, 3)
        self.assertEqual(action["resource_ids"], [])

    def test_qwen_unavailable_is_structured_error(self):
        result = self.agent([QwenError("not running")]).run("battery drain")
        self.assertEqual(result.package.status, "error")
        self.assertEqual(result.package.resources, [])
        self.tavily.search.assert_not_called()

    def test_inspection_then_finish(self):
        inspect = lambda p: {"action": "inspect_resource", "resource_id": p["candidates"][0]["resource_id"]}
        result = self.agent([first(), inspect, finish_first]).run("battery parasitic current draw")
        self.assertEqual(result.package.status, "success")
        self.assertIn("excerpt", result.trajectory[1]["observation"])

    def test_off_topic_is_empty_and_does_not_search_web(self):
        result = self.agent([first("chocolate cake", "How do I bake chocolate cake?"), finish_first]).run("How do I bake chocolate cake?")
        self.assertEqual(result.package.status, "no_results")
        self.tavily.search.assert_not_called()

    def test_refinement_cannot_switch_to_unrelated_local_topic(self):
        index = LocalResourceIndex([self.folder])
        self.assertEqual(index.search("battery parasitic current draw", anchor="oscilloscope CAN bus"), [])

    def test_budgets_and_empty_early_finish(self):
        result = self.agent([first("CAN bus", "CAN bus"), {"action": "finish", "resource_ids": []},
            {"action": "search_web", "query": "CAN bus"}, {"action": "search_web", "query": "CAN bus"},
            finish_first]).run("CAN bus")
        self.assertEqual(self.tavily.search.call_count, 1)
        self.assertEqual(result.package.status, "no_results")

    def test_invalid_query_does_not_call_tools(self):
        agent = self.agent([])
        for query in ("", None, "a" * 2001):
            self.assertEqual(agent.run(query).package.status, "error")
        self.tavily.search.assert_not_called()

    def test_existing_facade_contract(self):
        core = self.agent([first(), finish_first, first(), finish_first])
        facade = ResourceAgent(Mock(), self.tavily, Mock(), Config(), recommendation_agent=core)
        result = facade.run("battery parasitic current draw")
        self.assertIsInstance(result, AgentResult)
        self.assertEqual(result.package.model_dump()["resources"][0]["url"], URL)
        self.assertEqual(facade.search("battery parasitic current draw")["status"], "success")

    def test_web_filters_invalid_offtopic_dead_and_duplicate_links(self):
        self.cfg.verify_web_links = True
        checker = Mock(side_effect=lambda url, timeout: ("dead" not in url, "checked"))
        entries = [TavilyResult("Battery parasitic draw", url, TEXT, 0.9, "") for url in
                   ("http://127.0.0.1/private", "javascript:bad", "https://example.com/dead",
                    URL, "https://youtu.be/abcdefghijk")]
        entries.append(TavilyResult("Cake recipe", "https://example.com/cake", "Bake chocolate cake", 1, ""))
        entries.append(TavilyResult("Battery", "https://example.com/nan", TEXT, float("nan"), ""))
        self.tavily.search.return_value = TavilySearchResponse("", entries)
        hits, error, _ = WebResourceSearch(self.tavily, self.cfg, checker).search("battery", "battery parasitic draw")
        self.assertIsNone(error)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["url"], URL)
        self.assertEqual(hits[0]["accessibility"], "checked")

    def test_ollama_schema_and_transport_failure(self):
        client = OllamaClient(self.cfg)
        import requests
        with patch("src.llm.ollama_client.requests.Session") as session:
            s = session.return_value.__enter__.return_value
            s.post.side_effect = requests.Timeout("secret")
            with self.assertRaises(QwenError) as exc:
                client.chat([], {"type": "object"})
            self.assertNotIn("secret", str(exc.exception))
            self.assertFalse(s.trust_env)
            self.assertEqual(s.post.call_args.kwargs["json"]["format"], {"type": "object"})

    def test_ollama_incomplete_generation_is_not_accepted(self):
        client = OllamaClient(self.cfg)
        with patch("src.llm.ollama_client.requests.Session") as session:
            response = session.return_value.__enter__.return_value.post.return_value
            response.json.return_value = {"done": True, "done_reason": "length", "message": {"content": '{"action":'}}
            with self.assertRaises(QwenError):
                client.chat([], {"type": "object"})

    def test_missing_tavily_key_never_makes_http_call(self):
        from src.tools.tavily_tool import TavilySearchTool
        tool = TavilySearchTool(api_key=None)
        with patch.object(tool._session, "post") as post:
            hits, error, _ = WebResourceSearch(tool, self.cfg).search("CAN bus", "CAN bus")
        self.assertEqual(hits, [])
        self.assertEqual(error, "web_search_failed")
        post.assert_not_called()

    def test_config_thresholds_validated(self):
        for value in (-1, 0, 1.1, float("nan"), True):
            with self.assertRaises(ValueError):
                RecommendationConfig(local_threshold=value)


if __name__ == "__main__":
    unittest.main()
