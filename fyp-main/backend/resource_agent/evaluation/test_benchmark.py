"""Offline checks of the benchmark itself; mocks are never comparison results."""
import unittest
from unittest.mock import patch

from benchmark import canonical, chat, group_coverage, run_case, valid_action


class BenchmarkTests(unittest.TestCase):
    def test_logged_request_is_a_snapshot(self):
        messages = [{"role": "user", "content": "battery"}]
        with patch("benchmark.request", return_value={"message": {"content": '{"action":"finish"}'}}):
            result = chat("fake", messages)
        messages.append({"role": "assistant", "content": "later turn"})
        self.assertEqual(len(result["request"]["messages"]), 1)

    def test_same_video_deduplicates(self):
        self.assertEqual(canonical("https://youtu.be/abc123?t=20"),
                         canonical("https://www.youtube.com/watch?v=abc123&feature=share"))

    def test_first_action_requires_translation_and_local_search(self):
        self.assertFalse(valid_action({"action": "search_web", "query": "battery"}, first=True))
        self.assertFalse(valid_action({"action": "search_local", "query": "battery"}, first=True))
        self.assertTrue(valid_action({"action": "search_local", "query": "battery", "translation": "Battery"}, first=True))

    def test_duplicate_ids_rejected(self):
        self.assertFalse(valid_action({"action": "finish", "resource_ids": ["r1", "r1"], "reason": "x"}))

    def test_missing_groups_not_awarded_full_score(self):
        self.assertEqual(group_coverage("battery", [["battery"], ["overnight", "parked"]]), 0.5)

    def test_invalid_id_not_accepted_as_recommendation(self):
        class Index:
            def search(self, query):
                return []
        case = {"id": "test", "query": "battery", "language": "english", "intent": "battery",
                "translation_groups": [["battery"]], "evidence_groups": [["battery"]]}
        actions = [{"action": "search_local", "query": "battery", "translation": "battery"},
                   {"action": "finish", "resource_ids": ["invented"], "reason": "x"}]
        with patch("benchmark.chat", side_effect=[{"action": a, "raw_content": "{}"} for a in actions]):
            result = run_case("fake", case, Index())
        self.assertFalse(result["success"])
        self.assertEqual(result["selected"], [])
        self.assertIn("unknown_or_below_threshold_selection", result["policy_violations"])


if __name__ == "__main__":
    unittest.main()
