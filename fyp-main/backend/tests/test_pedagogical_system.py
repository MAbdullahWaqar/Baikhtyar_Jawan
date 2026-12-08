"""Comprehensive Test Suite & Edge-Case Verification for the Pedagogical Reasoning Agent.

Covers:
1. Strict Anti-Leakage Guarantees (01/02/03/07 100% held out from ChromaDB v2 & corpora)
2. OCR & Corpus Quality (TEVTA 1-Yr OCR, BTEC electrical filtering, NAVTTC typo purge, boilerplate removal)
3. Multilingual Query Expansion & Taxonomy Mapping Edge Cases
4. Hybrid Retrieval + LlamaIndex Auto-Merging + BGE-M3 Reranker + OOD Confidence Gate
5. Purely Dynamic Prompts (0% hardcoded 9-section template), Safety Callouts, Script Purity
6. Conditional LangGraph Routing Edge Cases (OOD refusal bypass, follow-up resource skipping)
7. Live Local Gemma 4 12B End-to-End Integration Tests (English, Roman Urdu, Urdu, OOD, Follow-up)
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("HF_HOME", str(BACKEND_DIR / "models" / ".hf_cache"))
os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", str(BACKEND_DIR / "models" / ".hf_cache"))

from indexing.taxonomy_mapper import map_to_taxonomy, normalize_language, normalize_skill_level
from llm_client import GEMMA_12B_MODEL, verify_gemma_12b_available
from pedagogical_agent import user_asked_for_resources
from pedagogical_langgraph import build_pedagogical_graph, set_rag
from prompts.pedagogical_prompts import (
    build_dynamic_user_prompt,
    build_refusal_message,
    build_system_prompt,
    check_roman_urdu_script_purity,
    needs_safety_callout,
)
from retrieval.hybrid_rerank_rag import (
    HybridRerankRAG,
    detect_query_script,
    expand_multilingual_query,
)

PROCESSED_DIR = BACKEND_DIR / "data" / "processed_corpora"
STORE_DIR = BACKEND_DIR / "data" / "llamaindex_store"
EVAL_DIR = BACKEND_DIR / "data" / "eval"


# =====================================================================
# 1. ANTI-LEAKAGE & CORPUS QUALITY TESTS
# =====================================================================

def test_ocr_tevta_1yr_extracted_cleanly():
    ocr_path = PROCESSED_DIR / "tevta_1yr_ocr.json"
    assert ocr_path.is_file(), "TEVTA 1-Yr OCR output missing!"
    data = json.loads(ocr_path.read_text(encoding="utf-8"))
    assert data["total_pages"] == 31
    assert data["non_empty_pages"] >= 20, f"Too few OCR pages extracted: {data['non_empty_pages']}"
    assert data["total_chars"] >= 10000, f"OCR text too sparse: {data['total_chars']} chars"


def test_strict_anti_leakage_in_corpora_and_index():
    manifest_path = PROCESSED_DIR / "corpus_manifest.json"
    parents_path = PROCESSED_DIR / "parent_sections.jsonl"
    bench_path = EVAL_DIR / "qa_benchmark_v1.jsonl"
    assert manifest_path.is_file() and parents_path.is_file() and bench_path.is_file()

    # Load all 350 frozen QA benchmark questions to prove 0% test leakage
    eval_q_keys = set()
    with bench_path.open("r", encoding="utf-8") as bf:
        for line in bf:
            row = json.loads(line)
            qk = re.sub(r"\W+", "", (row.get("question") or "").lower())[:140]
            if len(qk) >= 30:
                eval_q_keys.add(qk)

    # Files that must NEVER appear in the RAG corpus
    forbidden_substrings = (
        "01_qa_english",
        "06_reasoning_kto",
        "07_senior_bloom_qa",
        "08_senior_instruction",
        "09_senior_transcript",
        "senior-bloom-qa",
        "course1qas",
        "course2qas",
        "course3-1qas",
        "course3-2qas",
    )

    bodies = set()
    langs = set()
    btec_l2_units = set()
    btec_l3_units = set()
    with parents_path.open("r", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            src = (row.get("source_file") or "").lower()
            for bad in forbidden_substrings:
                assert bad not in src, f"LEAKAGE DETECTED: {src} matched forbidden {bad}"
            bodies.add(row["curriculum_body"])
            langs.add(row["language"])

            norm_txt = re.sub(r"\W+", "", row["text"].lower())
            for qk in eval_q_keys:
                assert qk not in norm_txt, f"EVAL BENCHMARK LEAKED INTO CORPUS: {row['parent_id']}"

            txt_low = row["text"].lower()
            assert "graphic designing and video editing" not in txt_low, "NAVTTC p.2 typo survived cleaning!"
            assert "skip navigation" not in txt_low, "Web navigation boilerplate survived cleaning!"
            assert "publisher specifically disclaims" not in txt_low, "Publisher disclaimer survived cleaning!"

            if row["course_track"] == "btec_l2":
                m = re.search(r"Unit\s+(\d+)", row["unit_or_module"])
                if m:
                    btec_l2_units.add(int(m.group(1)))
            if row["course_track"] == "btec_l3":
                m = re.search(r"Unit\s+(\d+)", row["unit_or_module"])
                if m:
                    btec_l3_units.add(int(m.group(1)))

    # All required curriculum + textbook + leakage-free workshop bodies present
    for required in ("BTEC", "TEVTA", "NAVTTC", "TEXTBOOK", "TEXTBOOK_UR", "COURSE_LESSON", "DIAGNOSTIC_CASE", "WORKSHOP_UR"):
        assert required in bodies, f"Missing curriculum body: {required}"

    # Uswa seed catalog exported cleanly
    assert (PROCESSED_DIR / "uswa_youtube_seed_catalog.json").is_file()

    # Strictly normalized languages only
    assert langs == {"en", "ur"}, f"Unexpected language labels: {langs}"

    # Non-electrical BTEC units must be excluded
    assert btec_l2_units.issubset({1, 2, 3, 5, 6, 7, 8, 10}), f"Unwanted BTEC L2 units indexed: {btec_l2_units}"
    assert btec_l3_units.issubset({1, 2, 9, 10}), f"Unwanted BTEC L3 units indexed: {btec_l3_units}"
    assert 8 in btec_l2_units and 10 in btec_l2_units, f"BTEC L2 Units 8 & 10 must be indexed! Got: {btec_l2_units}"
    assert 10 in btec_l3_units, "BTEC L3 Unit 10 (Engine Management Systems) must be indexed!"


# =====================================================================
# 2. TAXONOMY, MULTILINGUAL EXPANSION & EDGE CASES
# =====================================================================

def test_taxonomy_mapping_and_short_acronym_boundary():
    # Edge case: 'practice' contains 'ac' substring — must NOT map to AC / Body Control!
    res = map_to_taxonomy("Workshop safety practices and PPE", "Safe bench work and eye protection")
    assert res["taxonomy_subtopic_id"] == "1.2"

    res2 = map_to_taxonomy("Alternator rectifier charging test", "Measure voltage across battery terminals")
    assert res2["taxonomy_subtopic_id"] == "2.1"

    res3 = map_to_taxonomy("CAN bus 120 ohm terminating resistor", "CAN high and CAN low twisted pair")
    assert res3["taxonomy_subtopic_id"] == "4.2"


def test_multilingual_query_expansion_and_script_detection():
    _, exp_ru, sc_ru = expand_multilingual_query("Starter motor sirf click karta hai, dynamo charge nahi kar raha")
    assert sc_ru == "roman_urdu"
    assert "alternator" in exp_ru.lower() and "solenoid" in exp_ru.lower()

    _, exp_ur, sc_ur = expand_multilingual_query("آلٹرنیٹر بیٹری کو کیسے چارج کرتا ہے؟")
    assert sc_ur == "ur"
    assert "alternator" in exp_ur.lower() and "battery" in exp_ur.lower()

    # Empty & whitespace edge cases
    c, e, s = expand_multilingual_query("   ")
    assert c == "" and e == "" and s == "en"


def test_language_and_skill_normalization_edge_cases():
    assert normalize_language("English", "آلٹرنیٹر بیٹری کو چارج کرتا ہے اور وولٹیج بناتا ہے") == "ur"
    assert normalize_language("Urdu", "The alternator charges the 12V lead-acid battery while the engine runs.") == "en"
    assert normalize_skill_level("Easy") == "Beginner"
    assert normalize_skill_level("hard") == "Advanced"
    assert normalize_skill_level(None) == "All"


# =====================================================================
# 3. PURELY DYNAMIC PROMPTS, SAFETY & SCRIPT PURITY
# =====================================================================

def test_prompts_are_purely_dynamic_no_hardcoded_9_sections():
    prompt = build_dynamic_user_prompt(
        mode="interactive_lesson",
        query="",
        topic="Car Battery Voltage Testing",
        skill_level="Beginner",
        strengths=["Safety"],
        weaknesses=["Multimeter"],
        course_track="tevta_6m",
        evidence_block="### Evidence 1 [TEVTA 6M, p.7]\nResting battery voltage is 12.6V.",
    )
    assert "MANDATORY 9-SECTION STRUCTURE" not in prompt
    assert "## 1. Lesson Title" not in prompt
    assert "## 9. Suggested Next Topics" not in prompt
    assert "Workshop Safety" in prompt  # Safety guardrail automatically triggered for battery!


def test_safety_callout_trigger_edge_cases():
    assert needs_safety_callout("SRS airbag warning light diagnosis") is True
    assert needs_safety_callout("Jump starting a lead-acid battery") is True
    assert needs_safety_callout("Identifying a flathead screwdriver") is False


def test_roman_urdu_script_purity_checker():
    assert check_roman_urdu_script_purity("Alternator 14.2V par battery charge karta hai.")["is_pure_latin"] is True
    assert check_roman_urdu_script_purity("Alternator बैटरी charge karta hai")["devanagari_chars"] > 0
    assert check_roman_urdu_script_purity("Alternator بیٹری charge karta hai")["arabic_script_chars"] > 0


def test_resource_ask_detection():
    assert user_asked_for_resources("Is par koi YouTube video do") is True
    assert user_asked_for_resources("Battery resting voltage kitna hota hai?") is False


def test_plan_pedagogy_multilingual_english_query_is_string():
    from pedagogical_langgraph import node_plan_pedagogy

    ru = node_plan_pedagogy({
        "query": "Alternator battery charge kyun nahi karta jab engine chal raha ho?",
        "requested_mode": "diagnostic_guidance",
        "preferred_language": "roman_urdu",
    })
    assert isinstance(ru["english_query"], str) and ru["english_query"].strip()
    assert ru["intent"] == "guided_diagnosis"
    assert ru["source_language"] == "roman_urdu"

    ur = node_plan_pedagogy({
        "query": "آلٹرنیٹر بیٹری کو کیسے چارج کرتا ہے؟",
        "preferred_language": "urdu",
    })
    assert isinstance(ur["english_query"], str) and ur["english_query"].strip()
    assert ur["source_language"] == "urdu"


# =====================================================================
# 4. HYBRID RETRIEVAL + AUTO-MERGING + BGE-M3 RERANKER + OOD GATE
# =====================================================================

@pytest.fixture(scope="module")
def live_rag() -> HybridRerankRAG:
    return HybridRerankRAG(use_reranker=True, use_auto_merging=True)


def test_rag_english_conceptual_and_dtc_bm25(live_rag: HybridRerankRAG):
    assert live_rag.count() > 2000
    assert live_rag.parent_count() > 500

    r1 = live_rag.retrieve("What is the normal resting voltage of a fully charged 12V car battery?", top_k=5)
    assert r1["evidence_sufficient"] is True
    blob = " ".join(it["text"].lower() for it in r1["items"])
    assert "12.6" in blob or "battery" in blob

    # Exact DTC / EFI query exercising BM25 lexical fusion
    r2 = live_rag.retrieve("OBD-II diagnostic trouble code oxygen sensor closed loop fuel trim", top_k=5)
    assert r2["evidence_sufficient"] is True
    assert r2["items"][0]["rerank_score"] >= live_rag.rerank_threshold


def test_rag_roman_urdu_and_urdu_script_retrieval(live_rag: HybridRerankRAG):
    ru = live_rag.retrieve("Starter motor sirf click karta hai lekin engine crank nahi hota", top_k=5)
    assert ru["evidence_sufficient"] is True
    blob_ru = " ".join(it["text"].lower() for it in ru["items"])
    assert "starter" in blob_ru or "solenoid" in blob_ru

    ur = live_rag.retrieve("آلٹرنیٹر بیٹری کو کیسے چارج کرتا ہے؟", top_k=5)
    assert ur["evidence_sufficient"] is True
    blob_ur = " ".join(it["text"].lower() for it in ur["items"])
    assert ("alternator" in blob_ur) or ("آلٹرنیٹر" in blob_ur) or ("charging" in blob_ur)


def test_rag_ood_and_edge_case_queries(live_rag: HybridRerankRAG):
    # Empty query must never crash
    empty = live_rag.retrieve("   ", top_k=5)
    assert empty["evidence_sufficient"] is False and empty["items"] == []

    # Very long query must not crash
    long_q = ("alternator charging voltage test " * 250).strip()
    long_res = live_rag.retrieve(long_q, top_k=3)
    assert len(long_res["items"]) > 0

    # Out-of-domain queries must be rejected by reranker confidence gate
    for ood_q in (
        "How do I cook authentic Lahori chicken biryani step by step?",
        "Write a Python FastAPI server with JWT authentication",
        "شعر و شاعری میں مرزا غالب کا اسلوب بیان کریں۔",
    ):
        res = live_rag.retrieve(ood_q, top_k=5)
        assert res["evidence_sufficient"] is False, (
            f"OOD query falsely accepted (max_score={res['max_score']}): {ood_q}"
        )


def test_langgraph_conditional_refusal_bypasses_llm(live_rag: HybridRerankRAG):
    set_rag(live_rag)
    graph = build_pedagogical_graph()
    out = graph.invoke({
        "student_id": "test_ood",
        "query": "Give me a recipe for baking sourdough bread at home",
        "preferred_language": "roman_urdu",
        "skill_level": "Beginner",
        "include_resources": True,
    })
    assert out["evidence_sufficient"] is False
    assert out["telemetry"]["refused"] is True
    assert out["recommended_resources"] == []
    assert check_roman_urdu_script_purity(out["response"])["is_pure_latin"] is True


# =====================================================================
# 5. LIVE LOCAL GEMMA 4 12B END-TO-END INTEGRATION TESTS
# =====================================================================

def test_gemma_12b_end_to_end_dynamic_multilingual(live_rag: HybridRerankRAG):
    info = verify_gemma_12b_available()
    assert info.get("installed"), f"Local Gemma 4 12B ({GEMMA_12B_MODEL}) not installed/running: {info}"

    set_rag(live_rag)
    graph = build_pedagogical_graph()

    # Case A: Roman Urdu dynamic interactive lesson (no 9-section boilerplate, pure Latin)
    res_ru = graph.invoke({
        "student_id": "test_ru_1",
        "topic": "Testing Car Battery Voltage and Alternator Charging",
        "requested_mode": "interactive_lesson",
        "course_track": "tevta_6m",
        "skill_level": "Beginner",
        "strengths": ["Basic safety"],
        "weaknesses": ["Multimeter settings"],
        "preferred_language": "roman_urdu",
        "include_resources": False,
    })
    ans_ru = res_ru["response"]
    assert len(ans_ru) > 200
    assert res_ru["telemetry"]["model"] == GEMMA_12B_MODEL
    assert "## 9. Suggested Next Topics" not in ans_ru
    purity = check_roman_urdu_script_purity(ans_ru)
    assert purity["is_pure_latin"] is True, f"Script contamination in Roman Urdu: {purity}\n{ans_ru[:400]}"

    # Case B: Follow-up turn skips resource agent and answers concisely
    res_fu = graph.invoke({
        "student_id": "test_ru_1",
        "topic": "Testing Car Battery Voltage and Alternator Charging",
        "query": "Agar engine start hone par multimeter 12.1V dikhaye toh kya masla hai?",
        "skill_level": "Beginner",
        "preferred_language": "roman_urdu",
        "is_follow_up": True,
        "prior_context": ans_ru[:1500],
        "include_resources": False,
    })
    assert len(res_fu["response"]) > 80
    assert res_fu["recommended_resources"] == []
    assert check_roman_urdu_script_purity(res_fu["response"])["is_pure_latin"] is True

    # Case C: Urdu script diagnostic question (must classify as guided_diagnosis!)
    res_ur = graph.invoke({
        "student_id": "test_ur_1",
        "query": "اسٹارٹر موٹر کلک کرتی ہے لیکن انجن کرینک نہیں ہوتا، ملٹی میٹر سے کیسے چیک کریں؟",
        "skill_level": "Intermediate",
        "preferred_language": "ur",
        "include_resources": False,
    })
    assert res_ur["intent"] == "guided_diagnosis", f"Expected guided_diagnosis for Urdu fault query, got {res_ur['intent']}"
    ans_ur = res_ur["response"]
    assert len(ans_ur) > 120
    assert check_roman_urdu_script_purity(ans_ur)["arabic_script_chars"] >= 30
