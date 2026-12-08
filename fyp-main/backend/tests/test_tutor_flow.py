import json
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pedagogical_langgraph as tutor
import language_layer
import llm_client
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
        payload = {
            "model": "learner-backbone",
            "messages": [{"role": "user", "content": "relay"}],
            "tools": ["tool fixture"],
            "tool_choice": "required",
            "response_format": {"type": "json_object", "schema": {"type": "object"}},
            "chat_template_kwargs": {"enable_thinking": False},
        }
        with patch("inference_gateway.requests.Session") as transport:
            send = transport.return_value.__enter__.return_value.request
            send.return_value = request
            client = create_app("http://127.0.0.1:8081").test_client()
            result = client.post("/v1/chat/completions/input_tokens", json=payload)
            self.assertEqual(result.json, {"input_tokens": 12})
            self.assertEqual(send.call_args.kwargs["json"], payload)
            result = client.post("/v1/chat/completions", json=payload,
                                 headers={"X-BJ-Inference-Priority": "background"})
            self.assertEqual(result.status_code, 200)
            self.assertEqual(send.call_args.kwargs["json"], payload)

    def test_gateway_failure_does_not_switch_inference_servers(self):
        with (
            patch.dict("os.environ", {"PREFER_INFERENCE_GATEWAY": "1"}),
            patch.object(llm_client, "_call_via_gateway", side_effect=RuntimeError("Gateway busy")),
            patch.object(llm_client, "_gateway_online", return_value=False),
            patch.object(llm_client.requests, "post") as direct_request,
            patch.object(llm_client.requests, "get") as direct_status,
        ):
            with self.assertRaisesRegex(RuntimeError, "Gateway busy"):
                llm_client.call_gemma_12b([{"role": "user", "content": "Explain a relay."}])
            direct_request.assert_not_called()
            self.assertFalse(llm_client.verify_gemma_12b_available()["installed"])
            direct_status.assert_not_called()

    def test_ollama_receives_the_schema_in_openai_format(self):
        schema = {"type": "object", "properties": {"answer": {"type": "string"}}}
        with patch("inference_gateway.requests.Session") as transport:
            send = transport.return_value.__enter__.return_value.request
            send.return_value.status_code = 200
            send.return_value.content = b"{}"
            send.return_value.headers = {"Content-Type": "application/json"}
            client = create_app("http://127.0.0.1:11434", upstream_model="gemma").test_client()
            result = client.post("/v1/chat/completions", json={
                "response_format": {"type": "json_object", "schema": schema},
            })
            self.assertEqual(result.status_code, 200)
            forwarded = send.call_args.kwargs["json"]
        self.assertEqual(forwarded["model"], "gemma")
        self.assertEqual(forwarded["response_format"], {
            "type": "json_schema", "json_schema": {"name": "response", "schema": schema},
        })

    def test_ollama_memory_calls_must_have_valid_arguments(self):
        payload = {
            "messages": [{"role": "user", "content": "I struggle with relays."}],
            "tools": [{"type": "function", "function": {
                "name": "LearnerMemory",
                "parameters": {
                    "type": "object", "properties": {"topic": {"type": "string"}}, "required": ["topic"],
                },
            }}],
        }
        with patch("inference_gateway.requests.Session") as transport:
            send = transport.return_value.__enter__.return_value.request
            upstream = send.return_value
            upstream.status_code = 200
            upstream.ok = True
            client = create_app("http://127.0.0.1:11434", upstream_model="gemma").test_client()
            headers = {"X-BJ-Inference-Priority": "background"}
            for arguments, status in [({}, 502), ({"topic": "relays"}, 200)]:
                upstream.json.return_value = {"choices": [{"message": {"content": json.dumps({
                    "tool_calls": [{"name": "LearnerMemory", "arguments": arguments}],
                })}}]}
                result = client.post("/v1/chat/completions", json=payload, headers=headers)
                self.assertEqual(result.status_code, status)
                self.assertNotIn("tools", send.call_args.kwargs["json"])
            choice = result.json["choices"][0]
            self.assertEqual(choice["finish_reason"], "tool_calls")
            self.assertEqual(json.loads(choice["message"]["tool_calls"][0]["function"]["arguments"]),
                             {"topic": "relays"})


class TutorTests(unittest.TestCase):
    def test_respond_language_request_is_scoped_to_one_turn(self):
        for label, target in [("English", "english"), ("Urdu", "urdu"), ("Roman Urdu", "roman_urdu")]:
            with self.subTest(language=label):
                plan = tutor.node_plan_pedagogy({
                    "query": f"Explain a relay. Please respond in {label} for this reply only.",
                    "preferred_language": "urdu",
                })
                self.assertEqual(plan["reply_language"], target)
                self.assertIsNone(plan["standing_reply_language"])

    def test_overlapping_turns_wait_for_their_own_context(self):
        memory_reads = threading.Barrier(2, timeout=3)
        resource = {"title": "Relay test", "url": "https://example.test/relay",
                    "excerpt": "Explains how the coil terminals are identified."}

        roman_urdu = "Relay ka test bata dein. Is baar jawab English mein dein. Video do."
        english = "Explain volts"

        def read_mem(learner_id, query=""):
            memory_reads.wait()
            return {
                "student_id": learner_id,
                "completed_topics": [],
                "recurring_weaknesses": [],
                "profile": {"experience": learner_id},
                "facts": [{"kind": "fact", "topic": "relay", "content": f"memory_for_{learner_id}"}],
                "memory_language": "urdu",
                "memory_status": "ready",
                "interaction_count": 1,
            }

        def synth(messages, **kwargs):
            user_prompt = messages[-1]["content"]
            self.assertIn("curriculum excerpt", user_prompt)
            if "memory_for_learner_a" in user_prompt:
                self.assertNotIn("memory_for_learner_b", user_prompt)
                self.assertIn(resource["excerpt"], user_prompt)
                return "A answer", {"model": "gemma4:12b-it-qat", "ok": True, "tokens_per_sec": 30.0}
            self.assertIn("memory_for_learner_b", user_prompt)
            self.assertNotIn(resource["excerpt"], user_prompt)
            return "B answer", {"model": "gemma4:12b-it-qat", "ok": True, "tokens_per_sec": 30.0}

        rag = Mock()
        rag.retrieve.return_value = {
            "items": [{
                "metadata": {"source_file": "BTEC", "curriculum_body": "BTEC", "unit_or_module": "Electrical"},
                "citation": "[BTEC L2]",
                "rerank_score": 0.85,
                "merged_from_parent": False,
                "snippet": "curriculum excerpt",
            }],
            "evidence_sufficient": True,
            "max_score": 0.85,
            "expanded_query": "relay testing",
            "latency_ms": 12.0,
        }
        rag.format_for_prompt.return_value = "curriculum excerpt"
        with (
            patch.object(tutor, "fetch_learner_memory", side_effect=read_mem),
            patch.object(tutor, "get_rag", return_value=rag),
            patch("resource_agent_bridge.lookup_resources", return_value=([resource], "ready")) as search,
            patch.object(tutor, "call_gemma_12b", side_effect=synth),
            ThreadPoolExecutor(max_workers=2) as pool,
        ):
            first = pool.submit(tutor.pedagogical_graph.invoke, {
                "learner_id": "learner_a",
                "query": roman_urdu,
                "preferred_language": "ur",
            })
            second = pool.submit(tutor.pedagogical_graph.invoke, {
                "learner_id": "learner_b",
                "query": english,
                "preferred_language": "ur",
                "include_resources": False,
            })
            first_result, second_result = first.result(timeout=5), second.result(timeout=5)
            self.assertEqual(first_result["response"], "A answer")
            self.assertEqual(first_result["reply_language"], "english")
            self.assertIsNone(first_result["standing_reply_language"])
            self.assertEqual(second_result["response"], "B answer")
            self.assertEqual(second_result["reply_language"], "urdu")
            self.assertEqual(search.call_count, 1)

    def test_protects_values_and_skips_english_localization(self):
        canonical = "Do not replace the 10 A fuse. See https://example.test/P0562."
        with patch.object(language_layer, "generate") as generate:
            self.assertEqual(language_layer.localize_reply(canonical, "english"), canonical)
            generate.assert_not_called()
            wrong = json.dumps({"items": ["20 A fuse ko na badlein. ⟦BJ1⟧"]})
            generate.return_value = wrong
            with self.assertRaises(language_layer.LanguageLayerError):
                language_layer.localize_reply(canonical, "roman_urdu")
            correct = json.dumps({"items": ["⟦BJ0⟧ A fuse ko na badlein. ⟦BJ1⟧"]})
            generate.side_effect = [wrong, correct]
            self.assertEqual(language_layer.localize_reply(canonical, "roman_urdu"),
                             "10 A fuse ko na badlein. https://example.test/P0562.")
            raw_passage = json.loads(generate.call_args.args[0])[0]
            self.assertIn("⟦BJ0⟧ A fuse", raw_passage)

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

    def test_normalization_retries_a_transliteration_of_urdu(self):
        initial = {"source_language": "urdu", "english_text": "Mujhe wiring diagrams parhne mein mushkil hoti hai."}
        repaired = {"source_language": "urdu", "english_text": "I have trouble reading wiring diagrams."}
        with patch.object(language_layer, "generate", side_effect=[
            json.dumps({"items": [initial]}), json.dumps({"items": [repaired]}),
        ]):
            text = language_layer.normalize_input("مجھے وائرنگ ڈایاگرام پڑھنے میں مشکل ہوتی ہے۔")
        self.assertEqual(text.english_text, repaired["english_text"])
        self.assertEqual(text.source_language, "urdu")


if __name__ == "__main__":
    unittest.main()
