import json
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pedagogical_langgraph as tutor
import language_layer
from inference_gateway import InferenceQueue, QueueBusy, create_app


class InferenceQueueTests(unittest.TestCase):
    def test_foreground_leads_and_background_gets_a_bounded_turn(self):
        scheduler = InferenceQueue(foreground_burst=2)
        running = []

        def call(name, background):
            with scheduler.slot(background=background, timeout=3):
                running.append(name)

        with ThreadPoolExecutor(max_workers=5) as pool:
            with scheduler.slot(background=False, timeout=3):
                jobs = []
                for name, background in [("memory", True), ("plan", False), ("quiz", False), ("reply", False)]:
                    jobs.append(pool.submit(call, name, background))
                    deadline = time.monotonic() + 1
                    while time.monotonic() < deadline:
                        with scheduler._condition:
                            if len(scheduler._interactive) + len(scheduler._background) == len(jobs):
                                break
                        time.sleep(0.005)
                    else:
                        self.fail("A call did not join the queue")
            for job in jobs:
                job.result(timeout=3)

        self.assertEqual(running, ["plan", "quiz", "memory", "reply"])

    def test_expired_call_releases_its_queue_position(self):
        scheduler = InferenceQueue(max_pending=1)
        with ThreadPoolExecutor(max_workers=1) as pool:
            with scheduler.slot(background=False, timeout=2):
                def expire():
                    with self.assertRaises(QueueBusy):
                        with scheduler.slot(background=False, timeout=0.02):
                            self.fail("The slot is occupied")
                pool.submit(expire).result(timeout=2)
        with scheduler.slot(background=False, timeout=1):
            self.assertTrue(scheduler._active)

    def test_gateway_preserves_token_counts_and_tool_payloads(self):
        request = Mock()
        request.status_code = 200
        request.content = b'{"input_tokens":12}'
        request.headers = {"Content-Type": "application/json"}
        schema = {"messages": [{"role": "user", "content": "relay"}], "tools": ["tool fixture"]}
        with patch("inference_gateway.requests.Session") as transport:
            send = transport.return_value.__enter__.return_value.request
            send.return_value = request
            client = create_app("http://127.0.0.1:8081").test_client()
            result = client.post("/v1/chat/completions/input_tokens", json=schema)
            self.assertEqual(result.json, {"input_tokens": 12})
            self.assertEqual(send.call_args.kwargs["json"], schema)
            result = client.post("/v1/chat/completions", json=schema,
                                 headers={"X-BJ-Inference-Priority": "background"})
            self.assertEqual(result.status_code, 200)
            self.assertEqual(send.call_args.kwargs["json"], schema)


class TutorTests(unittest.TestCase):
    def test_overlapping_turns_wait_for_their_own_context(self):
        memory_reads = threading.Barrier(2, timeout=3)
        resource = {"title": "Relay test", "url": "https://example.test/relay",
                    "excerpt": "Explains how the coil terminals are identified."}

        roman_urdu = "Relay ka test bata dein. Is baar jawab English mein dein."
        english = "Explain how to test a relay. Answer this time in English."

        def normalize(payload, _, **kwargs):
            text, = json.loads(payload)
            return json.dumps({"items": [{
                "source_language": "roman_urdu" if text == roman_urdu else "english",
                "english_text": english if text == roman_urdu else text,
            }]})

        def plan(payload, _, **kwargs):
            question = json.loads(payload)["question"]
            self.assertIn(question, (english, "Explain volts"))
            return json.dumps({
                "intent": "concept_explanation",
                "curriculum_query": "relay testing" if question == english else None,
                "resource_query": "relay testing" if question == english else None,
                "turn_reply_language": "english" if question == english else None,
            })

        def read(learner_id, query):
            memory_reads.wait()
            self.assertEqual(query, "relay testing" if learner_id == "learner_a" else "Explain volts")
            profile = Mock(model_dump=Mock(return_value={"experience": learner_id, "preferred_language": "urdu"}))
            return SimpleNamespace(profile=profile, memories=[])

        def final(prompt, _):
            self.assertIn("curriculum excerpt", prompt)
            if "learner_a" in prompt:
                self.assertNotIn("learner_b", prompt)
                self.assertIn(resource["excerpt"], prompt)
                self.assertIn(english, prompt)
                self.assertNotIn(roman_urdu, prompt)
                return "A answer"
            self.assertIn("learner_b", prompt)
            self.assertNotIn(resource["excerpt"], prompt)
            return "B answer"

        rag = Mock()
        rag.retrieve.return_value = [{"metadata": {"source": "BTEC", "topic": "Electrical"}}]
        rag.format_for_prompt.return_value = "curriculum excerpt"
        with (
            patch.object(language_layer, "generate", side_effect=normalize),
            patch.object(tutor, "generate", side_effect=plan),
            patch.object(tutor, "configured", return_value=True),
            patch.object(tutor, "tutor_memory", return_value=SimpleNamespace(context=read)),
            patch.object(tutor, "get_rag", return_value=rag),
            patch.object(tutor, "lookup_resources", return_value=([resource], "ready")) as search,
            patch.object(tutor, "call_local_gemma", side_effect=final),
            ThreadPoolExecutor(max_workers=2) as pool,
        ):
            first = pool.submit(tutor.pedagogical_graph.invoke, {"learner_id": "learner_a", "query": roman_urdu})
            second = pool.submit(tutor.pedagogical_graph.invoke, {"learner_id": "learner_b", "query": "Explain volts"})
            first_result, second_result = first.result(timeout=5), second.result(timeout=5)
            self.assertEqual(first_result["response"], "A answer")
            self.assertEqual(first_result["reply_language"], "english")
            self.assertIsNone(first_result["standing_reply_language"])
            self.assertEqual(second_result["response"], "B answer")
            self.assertEqual(second_result["reply_language"], "urdu")
            search.assert_called_once_with("relay testing", skill_level="Beginner")

    def test_protects_values_and_skips_english_localization(self):
        canonical = "Do not replace the 10 A fuse. See https://example.test/P0562."
        with patch.object(language_layer, "generate") as generate:
            self.assertEqual(language_layer.localize_reply(canonical, "english"), canonical)
            generate.assert_not_called()
            generate.return_value = json.dumps({"items": ["20 A fuse ko na badlein. https://example.test/P0562."]})
            with self.assertRaises(language_layer.LanguageLayerError):
                language_layer.localize_reply(canonical, "roman_urdu")
            generate.return_value = json.dumps({"items": ["10 A fuse ko na badlein. https://example.test/P0562."]})
            self.assertIn("na badlein", language_layer.localize_reply(canonical, "roman_urdu"))

    def test_roman_urdu_echo_is_retried_before_entering_english_workflow(self):
        original = "Relay ko disconnect karein aur pin 85 dekhein."
        echoed = json.dumps({"items": [{"source_language": "roman_urdu", "english_text": original}]})
        corrected = json.dumps({"items": [{"source_language": "roman_urdu",
                                            "english_text": "Disconnect the relay and check pin 85."}]})
        with patch.object(language_layer, "generate", side_effect=[echoed, corrected, echoed, echoed]) as generate:
            normalized = language_layer.normalize_input(original)
            self.assertEqual(normalized.english_text, "Disconnect the relay and check pin 85.")
            with self.assertRaises(language_layer.LanguageLayerError):
                language_layer.normalize_input(original)
            self.assertEqual(generate.call_count, 4)
        english = "Check the service manual."
        mislabeled = json.dumps({"items": [{"source_language": "urdu", "english_text": english}]})
        english_result = json.dumps({"items": [{"source_language": "english", "english_text": english}]})
        with patch.object(language_layer, "generate", side_effect=[mislabeled, english_result]):
            normalized = language_layer.normalize_input(english)
            self.assertEqual((normalized.english_text, normalized.source_language), (english, "english"))


if __name__ == "__main__":
    unittest.main()
