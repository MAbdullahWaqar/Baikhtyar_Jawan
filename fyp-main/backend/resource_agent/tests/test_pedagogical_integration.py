"""Exercise real pedagogical hooks/node through the bridge; no teaching/RAG calls."""
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(ROOT))

from test_recommendation import ScriptedModel, first, finish_first, URL, TEXT
from test_resource_search import FakeProvider, web
from src.agent import resource_search
from src.agent.recommendation_agent import RecommendationAgent
from src.models.resource_search import ProviderError
from src.llm.ollama_client import QwenError
from src.tools.local_resources import LocalResourceIndex
from src.tools.tavily_tool import TavilySearchResponse, TavilyResult
from src.utils.recommendation_config import RecommendationConfig


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PedagogicalIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Import real code while excluding RAG construction, database access and
        # shared .env loading from this isolated test process.
        rag = types.ModuleType("unified_rag")
        rag.UnifiedRAG = Mock(side_effect=AssertionError("RAG must not be invoked"))
        with patch.dict(sys.modules, {"unified_rag": rag}), patch("dotenv.load_dotenv", return_value=False):
            import resource_agent_bridge
            cls.bridge = resource_agent_bridge
            cls.pedagogical = load_module("integration_pedagogical", BACKEND / "pedagogical_agent.py")
            with patch.dict(sys.modules, {"pedagogical_agent": cls.pedagogical}):
                cls.graph = load_module("integration_graph", BACKEND / "pedagogical_langgraph.py")

    def setUp(self):
        modules = patch.dict(sys.modules, {"resource_agent_bridge": self.bridge})
        modules.start()
        self.addCleanup(modules.stop)
        network = patch("requests.sessions.Session.request", side_effect=AssertionError("HTTP disabled in integration tests"))
        network.start()
        self.addCleanup(network.stop)
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        (self.folder / "resources.json").write_text(json.dumps({"Battery drain": [
            {"url": URL, "transcript": TEXT}]}))
        self.config = RecommendationConfig(data_paths=[str(self.folder)], verify_web_links=False)
        self.tavily = Mock()
        self.tavily.search.return_value = TavilySearchResponse("", [])
        # Deterministic local-first path: fake DDGS, tiny corpus, one match suffices.
        self.ddgs = FakeProvider()
        patches = [patch.object(self.bridge, "_web_provider", self.ddgs),
                   patch.object(resource_search, "_default_index", LocalResourceIndex([self.folder])),
                   patch.dict("os.environ", {"LOCAL_MIN_MATCH_COUNT": "1"})]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.output = io.StringIO()
        self.capture = redirect_stdout(self.output)
        self.capture.__enter__()
        self.addCleanup(self.capture.__exit__, None, None, None)

    def install(self, actions, index=None):
        model = ScriptedModel(actions)
        agent = RecommendationAgent(self.config, model, self.tavily,
                                    index=index or LocalResourceIndex([self.folder]))
        self.agent_patch = patch.object(self.bridge, "_agent", agent)
        self.agent_patch.start()
        self.addCleanup(self.agent_patch.stop)
        return agent

    def test_pedagogical_hook_returns_local_resource_without_tavily(self):
        agent = self.install([first(), finish_first])
        query = "gari ki battery raat ko baith jati hai"
        result = self.pedagogical.query_resource_agent(query, language="roman_urdu", skill_level="Advanced")
        self.assertEqual(result, [{"type": "Video", "title": "Battery drain",
                                   "source": "www.youtube.com", "url": URL}])
        self.assertEqual(agent.llm.payloads[0]["learner_query"], query)
        self.assertEqual(agent.llm.payloads[0]["skill_level"], "advanced")
        self.tavily.search.assert_not_called()
        self.assertEqual(self.ddgs.calls, [])

    def test_graph_coordination_populates_existing_fields(self):
        self.install([first(), finish_first])
        output = self.graph.node_coordinate_resources({"topic": "battery parasitic current draw",
            "query": "battery goes flat", "skill_level": "Intermediate", "intent": "lesson_plan"})
        self.assertEqual(output["recommended_resources"][0]["url"], URL)
        self.assertEqual(output["recommended_resources"], output["recommended_resources_qwen"])
        self.assertEqual(output["recommended_resources_tavily"], [{"type": "Video", "title": "Battery drain",
                                                                   "source": "Curriculum library", "url": URL}])
        self.assertIsInstance(output["resource_latency_tavily_s"], float)
        self.assertIsInstance(output["resource_latency_qwen_s"], float)
        self.tavily.search.assert_not_called()
        self.assertEqual(self.ddgs.calls, [])

    def test_followup_without_resource_request_still_skips_agent(self):
        with patch.object(self.bridge, "get_resource_agent") as get_agent:
            output = self.graph.node_coordinate_resources({"is_follow_up": True, "query": "Explain that again"})
        get_agent.assert_not_called()
        self.assertEqual(output["status"], "resources_skipped")

    def test_followup_request_for_video_still_calls_agent(self):
        self.install([first(), finish_first])
        output = self.graph.node_coordinate_resources({"is_follow_up": True,
            "query": "Show me a video about battery parasitic current draw", "intent": "follow_up"})
        self.assertEqual(output["status"], "resources_coordinated")
        self.assertEqual(output["recommended_resources"][0]["url"], URL)
        self.tavily.search.assert_not_called()

    def test_eligible_web_fallback_reaches_pedagogical_handoff_once(self):
        self.tavily.search.return_value = TavilySearchResponse("", [TavilyResult(
            "CAN bus oscilloscope tutorial", "https://www.picoauto.com/library/can-bus",
            "Automotive CAN bus voltage signals measured with an oscilloscope.", 0.95, "picoauto.com")])
        self.ddgs.results = [web("CAN bus oscilloscope tutorial", "https://www.picoauto.com/library/can-bus",
                                 "Automotive CAN bus signals measured with an oscilloscope.")]
        self.install([first("oscilloscope CAN bus", "oscilloscope CAN bus"),
                      {"action": "search_web", "query": "CAN bus oscilloscope tutorial"}, finish_first],
                     index=LocalResourceIndex([]))
        result = self.pedagogical.query_resource_agent_comparison("CAN bus oscilloscope")
        self.assertEqual(len(result["qwen_tavily_resources"]), 1)
        self.assertEqual(result["qwen_tavily_resources"][0]["type"], "Article")
        self.assertEqual(self.tavily.search.call_count, 1)
        self.assertEqual(result["tavily_only_resources"], [{"type": "Article", "title": "CAN bus oscilloscope tutorial",
                                                            "source": "picoauto.com",
                                                            "url": "https://www.picoauto.com/library/can-bus"}])
        self.assertEqual(self.ddgs.calls, ["CAN bus oscilloscope"])

    def test_web_failure_does_not_break_resource_node(self):
        self.tavily.search.return_value = TavilySearchResponse("", error="timeout")
        self.ddgs.error = ProviderError(provider="ddgs", code="timeout", message="late", retryable=True)
        self.install([first("CAN bus", "CAN bus"), {"action": "search_web", "query": "CAN bus"}],
                     index=LocalResourceIndex([]))
        output = self.graph.node_coordinate_resources({"topic": "CAN bus", "intent": "lesson_plan"})
        self.assertEqual(output["recommended_resources"], [])
        self.assertEqual(output["status"], "resources_coordinated")
        self.assertIn("errors=ddgs:timeout", self.output.getvalue())

    def test_qwen_unavailable_still_returns_curriculum_resources(self):
        self.install([QwenError("not running")])
        output = self.graph.node_coordinate_resources({"topic": "battery", "intent": "lesson_plan"})
        self.assertEqual(output["recommended_resources_qwen"], [])
        self.assertEqual([r["url"] for r in output["recommended_resources"]], [URL])
        self.tavily.search.assert_not_called()
        self.assertEqual(self.ddgs.calls, [])

    def test_bridge_handles_initialization_failure_without_sensitive_logging(self):
        with patch.object(self.bridge, "get_resource_agent", side_effect=RuntimeError("private-secret")):
            result = self.pedagogical.query_resource_agent_comparison("battery")
        self.assertEqual(result["qwen_tavily_resources"], [])
        self.assertIsNone(result["qwen_tavily_latency_s"])
        self.assertEqual([r["url"] for r in result["tavily_only_resources"]], [URL])
        self.assertNotIn("private-secret", self.output.getvalue())

    def test_legacy_single_set_helper_uses_new_agent(self):
        self.install([first(), finish_first])
        self.assertEqual(self.bridge.fetch_resources("battery")[0]["url"], URL)
        self.tavily.search.assert_not_called()

    def test_factory_reuses_new_controller(self):
        with patch.object(self.bridge, "_agent", None), patch.object(self.bridge, "RecommendationAgent") as factory:
            first_agent = self.bridge.get_resource_agent()
            self.assertIs(first_agent, self.bridge.get_resource_agent())
        factory.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
