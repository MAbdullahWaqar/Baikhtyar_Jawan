"""Unified LangGraph Pedagogical Reasoning Workflow (Pedagogical + LangMem Memory + Resource Agent).

Pipeline:
  START
   -> 1. receive_context      (sanitize Module 1 profile, learner_id, language & track)
   -> 2. plan_pedagogy        (classify dynamic mode + 4-pillar taxonomy + language detection)
   -> 3. retrieve_and_rerank  (LlamaIndex Parent-Child + BGE-M3 Dense + BM25 RRF + Auto-Merging + BGE Reranker)
   -> [Conditional Evidence Gate (threshold = 0.035)]
        |-- insufficient evidence -> honest_refusal -> maintain_continuity -> END
        |-- sufficient evidence   -> 4. request_memory (Rashid's LangMem MemoryService)
                                  -> [Conditional Resource Router]
                                       |-- needed     -> 5a. coordinate_resources (Uswa's Resource Agent) -> 6. generate_dynamic_response
                                       |-- not needed -> 6. generate_dynamic_response
                                  -> 7. maintain_continuity -> END
"""

from __future__ import annotations

import re
import time
from threading import Lock
from typing import Any, Dict, List, Literal, Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from indexing.taxonomy_mapper import map_to_taxonomy
from llm_client import GEMMA_12B_MODEL, GATEWAY_BASE_URL, OLLAMA_BASE_URL, call_gemma_12b
from pedagogical_agent import (
    fetch_learner_memory,
    query_resource_agent,
    update_learner_memory,
    user_asked_for_resources,
)
from prompts.pedagogical_prompts import (
    build_dynamic_user_prompt,
    build_refusal_message,
    build_system_prompt,
)
from retrieval.hybrid_rerank_rag import HybridRerankRAG, detect_query_script, expand_multilingual_query

MODEL_NAME = GEMMA_12B_MODEL
LLAMA_CPP_BASE_URL = GATEWAY_BASE_URL


class TutoringState(TypedDict, total=False):
    # Inputs (from Module 1, Frontend, Sparky, Personalize)
    learner_id: str
    student_id: str
    query: str
    topic: str
    requested_mode: str          # interactive_lesson | guided_diagnosis | concept_explanation | study_plan | follow_up
    course_track: str            # auto | tevta_3m | tevta_6m | tevta_1yr | navttc_3m | navttc_6m | btec_l2 | btec_l3
    skill_level: str             # Beginner | Intermediate | Advanced
    strengths: List[str]
    weaknesses: List[str]
    preferred_language: str      # roman_urdu | en | ur (also accepts english | urdu)
    is_follow_up: bool
    prior_context: str
    include_resources: bool
    allow_resources: bool
    base_content: str            # optional assigned course lesson text for /api/personalize/content

    # Intermediate Agentic States
    intent: str                  # interactive_lesson | guided_diagnosis | concept_explanation | study_plan | follow_up
    topic_type: str              # theory | practical | both
    taxonomy_subtopic: str
    source_language: str         # english | urdu | roman_urdu
    reply_language: str          # english | urdu | roman_urdu
    english_query: str
    turn_reply_language: Optional[str]
    standing_reply_language: Optional[str]
    memory_language: str
    retrieved_items: List[Dict[str, Any]]
    context_str: str
    evidence_sufficient: bool
    max_rerank_score: float
    expanded_query: str
    retrieval_ms: float
    learner_memory: Dict[str, Any]
    memory_status: str
    curriculum_status: str
    resource_status: str

    # Final Outputs
    response: str
    lesson_plan: Optional[str]
    retrieved_sources: List[Dict[str, Any]]
    recommended_resources: List[Dict[str, Any]]
    telemetry: Dict[str, Any]
    status: str


_rag_instance: Optional[HybridRerankRAG] = None
_rag_lock = Lock()


def get_rag() -> HybridRerankRAG:
    global _rag_instance
    with _rag_lock:
        if _rag_instance is None:
            _rag_instance = HybridRerankRAG()
        return _rag_instance


def set_rag(instance: HybridRerankRAG) -> None:
    """Allow tests or evaluation scripts to inject a configured RAG instance."""
    global _rag_instance
    with _rag_lock:
        _rag_instance = instance


_DIAG_PATTERNS = re.compile(
    r"(?:\b(?:fault|click|clicking|not\s+start\w*|no\s+start|won'?t\s+start|crank\w*|troubleshoot\w*|diagnos\w*|kharab|problem|issue|"
    r"sound|noise|misfire|overheat\w*|garam|drain|dead|blow\w*\s+fuse|dim|flicker|warning\s+light|dtc|p0\d{3}|"
    r"nahi\s+chalta|start\s+nahi|charge\s+nahi|thanda\s+nahi)\b|"
    r"(?:کلک|خراب|خرابی|مسئلہ|مسائل|تشخیص|چیک\s*کریں|نہیں\s*ہوتا|نہیں\s*چلتا|نہیں\s*ہو\s*رہا|بند\s*ہو|خراب\s*ہو))",
    re.IGNORECASE,
)

_LESSON_PATTERNS = re.compile(
    r"\b(lesson\s+plan|teach\s+me|learn\s+in\s+detail|full\s+lesson|detailed\s+lesson)\b",
    re.IGNORECASE,
)

_PLAN_PATTERNS = re.compile(
    r"\b(study\s+plan|weekly\s+plan|learning\s+plan|roadmap|schedule|week\s+by\s+week|haftay\s+ka\s+plan)\b",
    re.IGNORECASE,
)

_REPLY_VERB = r"\b(?:answer|reply|respond|explain|write|jawab)\b.{0,28}\b"
_TURN_LANG_EN = re.compile(_REPLY_VERB + r"(?:in\s+english|english\s+mein)\b", re.I)
_TURN_LANG_UR = re.compile(_REPLY_VERB + r"(?:in\s+urdu|urdu\s+mein)\b|اردو\s+میں", re.I)
_TURN_LANG_RU = re.compile(_REPLY_VERB + r"roman\s+urdu\b", re.I)
_STANDING_LANG = re.compile(r"\b(?:from\s+now\s+on|always\s+reply|i\s+prefer\s+replies?|hamesha)\b", re.I)


def _to_prompt_lang(raw: str) -> str:
    val = (raw or "roman_urdu").strip().lower().replace(" ", "_").replace("-", "_")
    if val in ("roman_urdu", "roman"):
        return "roman_urdu"
    if val in ("ur", "urdu"):
        return "ur"
    return "en"


def _to_canonical_lang(raw: str) -> str:
    val = (raw or "roman_urdu").strip().lower().replace(" ", "_").replace("-", "_")
    if val in ("roman_urdu", "roman"):
        return "roman_urdu"
    if val in ("ur", "urdu"):
        return "urdu"
    return "english"


def node_receive_context(state: TutoringState) -> Dict[str, Any]:
    """Stage 1: Sanitize and normalize student profile, learner_id, and inputs."""
    raw_skill = (state.get("skill_level") or "Beginner").strip().lower()
    skill = (
        "Beginner"
        if raw_skill in ("beginner", "easy", "basic")
        else ("Advanced" if raw_skill in ("advanced", "hard") else "Intermediate")
    )
    prompt_lang = _to_prompt_lang(state.get("preferred_language") or "roman_urdu")
    canonical_lang = _to_canonical_lang(prompt_lang)

    strengths = [s.strip() for s in (state.get("strengths") or []) if isinstance(s, str) and s.strip()]
    weaknesses = [w.strip() for w in (state.get("weaknesses") or []) if isinstance(w, str) and w.strip()]
    track = (state.get("course_track") or "auto").strip().lower()
    learner_id = (state.get("learner_id") or state.get("student_id") or "stu_guest").strip()

    print(
        f"[Pedagogical 1] Context: learner={learner_id} skill={skill} lang={prompt_lang} track={track} weaknesses={weaknesses}",
        flush=True,
    )
    return {
        "learner_id": learner_id,
        "student_id": learner_id,
        "skill_level": skill,
        "preferred_language": prompt_lang,
        "reply_language": canonical_lang,
        "course_track": track,
        "strengths": strengths or ["General automotive interest"],
        "weaknesses": weaknesses or ["Multimeter usage"],
        "recommended_resources": [],
        "retrieved_sources": [],
        "memory_status": "disabled",
        "curriculum_status": "pending",
        "resource_status": "skipped",
        "status": "context_received",
    }


def node_plan_pedagogy(state: TutoringState) -> Dict[str, Any]:
    """Stage 2: Classify dynamic pedagogical mode, 4-pillar taxonomy, and script/language directives."""
    topic = (state.get("topic") or "").strip()
    query = (state.get("query") or "").strip()
    req_mode = (state.get("requested_mode") or "").strip().lower()
    combined = f"{topic} {query}".strip()

    if state.get("is_follow_up") or req_mode == "follow_up":
        intent = "follow_up"
    elif req_mode == "diagnostic_guidance":
        intent = "guided_diagnosis"
    elif req_mode in ("interactive_lesson", "guided_diagnosis", "concept_explanation", "study_plan"):
        intent = req_mode
    elif _PLAN_PATTERNS.search(combined):
        intent = "study_plan"
    elif _LESSON_PATTERNS.search(combined) or (topic and not query):
        intent = "interactive_lesson"
    elif _DIAG_PATTERNS.search(query):
        intent = "guided_diagnosis"
    else:
        intent = "concept_explanation"

    # Fast local script detection + explicit per-turn / standing language preference extraction
    script = detect_query_script(query or topic)
    source_lang = "urdu" if script == "ur" else ("roman_urdu" if script == "roman_urdu" else "english")
    turn_lang: Optional[str] = None
    if _TURN_LANG_RU.search(query):
        turn_lang = "roman_urdu"
    elif _TURN_LANG_UR.search(query):
        turn_lang = "urdu"
    elif _TURN_LANG_EN.search(query):
        turn_lang = "english"
    standing_lang = turn_lang if (turn_lang and _STANDING_LANG.search(query)) else None

    effective_canonical = turn_lang or _to_canonical_lang(state.get("preferred_language") or "roman_urdu")
    effective_prompt_lang = _to_prompt_lang(effective_canonical)

    # Provide an English-enriched search/memory query without adding an extra synchronous LLM roundtrip
    raw_q = query or topic
    english_q = (state.get("english_query") or "").strip()
    if not english_q:
        if source_lang != "english":
            _, english_q, _ = expand_multilingual_query(raw_q)
        else:
            english_q = raw_q

    tax = map_to_taxonomy(topic or query, combined)
    print(
        f"[Pedagogical 2] Mode='{intent}' | Taxonomy='{tax['taxonomy_subtopic']}' ({tax['topic_type']}) | lang={effective_prompt_lang}",
        flush=True,
    )
    return {
        "intent": intent,
        "topic_type": tax["topic_type"],
        "taxonomy_subtopic": tax["taxonomy_subtopic"],
        "source_language": source_lang,
        "english_query": english_q,
        "turn_reply_language": turn_lang,
        "standing_reply_language": standing_lang,
        "preferred_language": effective_prompt_lang,
        "reply_language": effective_canonical,
        "status": "pedagogy_planned",
    }


def node_retrieve_and_rerank(state: TutoringState) -> Dict[str, Any]:
    """Stage 3: Hybrid BGE-M3 + BM25 RRF + LlamaIndex Auto-Merging + BGE-M3 Cross-Encoder Rerank."""
    rag = get_rag()
    intent = state.get("intent") or "concept_explanation"
    topic = (state.get("topic") or "").strip()
    query = (state.get("query") or "").strip()

    if intent == "interactive_lesson":
        target_query = topic or query
    elif intent == "follow_up":
        target_query = " ".join(p for p in (topic, query) if p).strip()
    else:
        target_query = query or topic

    res = rag.retrieve(
        query=target_query,
        top_k=5,
        level=state.get("skill_level"),
        course_track=state.get("course_track"),
        intent=intent,
    )
    items = res["items"]
    context_str = rag.format_for_prompt(items)
    sources = [
        {
            "source": it["metadata"].get("source_file", "Curriculum"),
            "curriculum_body": it["metadata"].get("curriculum_body", "Reference"),
            "course_track": it["metadata"].get("course_track", "general"),
            "topic": it["metadata"].get("unit_or_module", "Automotive Electrical"),
            "page": it["metadata"].get("page_number", ""),
            "citation": it.get("citation", ""),
            "rerank_score": it.get("rerank_score", 0.0),
            "merged_from_parent": bool(it.get("merged_from_parent")),
            "snippet": it.get("snippet", ""),
        }
        for it in items
    ]
    sufficient = bool(res["evidence_sufficient"])
    print(
        f"[Pedagogical 3] Retrieved {len(items)} reranked blocks in {res['latency_ms']:.0f}ms "
        f"(max_score={res['max_score']:.3f}, sufficient={sufficient})",
        flush=True,
    )
    return {
        "retrieved_items": items,
        "context_str": context_str,
        "retrieved_sources": sources,
        "evidence_sufficient": sufficient,
        "max_rerank_score": float(res["max_score"]),
        "expanded_query": res["expanded_query"],
        "retrieval_ms": float(res["latency_ms"]),
        "curriculum_status": "ready" if sufficient else "refused",
        "status": "knowledge_retrieved",
    }


def route_evidence_gate(state: TutoringState) -> Literal["honest_refusal", "request_memory"]:
    """Conditional edge: refuse honestly if reranker finds no grounded curriculum evidence."""
    if not state.get("evidence_sufficient", False):
        # Allow follow-ups with prior tutoring context OR course lesson personalization with assigned base_content
        if (state.get("base_content") or "").strip():
            return "request_memory"
        if state.get("intent") == "follow_up" and (state.get("prior_context") or "").strip():
            return "request_memory"
        return "honest_refusal"
    return "request_memory"


def node_honest_refusal(state: TutoringState) -> Dict[str, Any]:
    """Grounded safety/scope refusal when evidence confidence is below threshold."""
    lang = state.get("preferred_language", "roman_urdu")
    q = state.get("query") or state.get("topic") or ""
    msg = build_refusal_message(q, lang)
    print(f"[Pedagogical Gate] Honest refusal triggered (max_score={state.get('max_rerank_score', 0):.3f})", flush=True)
    return {
        "response": msg,
        "lesson_plan": msg if state.get("intent") == "interactive_lesson" else None,
        "recommended_resources": [],
        "resource_status": "skipped",
        "telemetry": {"model": MODEL_NAME, "refused": True, "max_rerank_score": state.get("max_rerank_score", 0.0)},
        "status": "refused_out_of_scope",
    }


def node_request_memory(state: TutoringState) -> Dict[str, Any]:
    """Stage 4: Query Rashid's LangMem Learner-Memory Service (with graceful offline fallback)."""
    learner_id = state.get("learner_id") or state.get("student_id") or "stu_guest"
    query_for_mem = state.get("english_query") or state.get("query") or state.get("topic") or ""
    memory = fetch_learner_memory(learner_id, query_for_mem)
    mem_status = memory.get("memory_status", "disabled")
    mem_lang = memory.get("memory_language", "unknown")

    # Apply stored standing memory language preference only if user did not specify one for this turn
    updates: Dict[str, Any] = {
        "learner_memory": memory,
        "memory_status": mem_status,
        "memory_language": mem_lang,
        "status": "memory_requested",
    }
    profile = memory.get("profile") or {}
    for field, reported in (("strengths", "reported_strengths"), ("weaknesses", "reported_difficulties")):
        if profile.get(reported):
            updates[field] = list(dict.fromkeys([*profile[reported], *(state.get(field) or [])]))
    if not state.get("turn_reply_language") and mem_lang in ("english", "urdu", "roman_urdu"):
        if not state.get("preferred_language"):
            updates["reply_language"] = mem_lang
            updates["preferred_language"] = _to_prompt_lang(mem_lang)

    print(f"[Pedagogical 4] Learner memory fetched for learner='{learner_id}' (status={mem_status})", flush=True)
    return updates


def route_resources(state: TutoringState) -> Literal["coordinate_resources", "generate_dynamic_response"]:
    """Conditional edge: invoke Uswa's Resource Agent BEFORE synthesis ONLY when requested or needed."""
    if state.get("allow_resources") is False:
        return "generate_dynamic_response"
    if user_asked_for_resources(state.get("query") or ""):
        return "coordinate_resources"
    if not state.get("include_resources"):
        return "generate_dynamic_response"
    from resource_agent_bridge import is_topic_question

    topic_query = state.get("english_query") or state.get("query") or state.get("topic") or ""
    return "coordinate_resources" if is_topic_question(topic_query) else "generate_dynamic_response"


def node_coordinate_resources(state: TutoringState) -> Dict[str, Any]:
    """Stage 5a: Coordinate local-first curriculum & web resources (Uswa's Resource Agent)."""
    t0 = time.perf_counter()
    intent = state.get("intent") or "concept_explanation"
    search_topic = (state.get("english_query") or state.get("topic") or state.get("query") or "automotive electrical").strip()
    if intent == "guided_diagnosis" and "diagnos" not in search_topic.lower():
        search_topic = f"{search_topic} automotive diagnostic troubleshooting"

    resources: List[Dict[str, Any]] = []
    status = "empty"
    try:
        from resource_agent_bridge import lookup_resources

        resources, status = lookup_resources(search_topic, skill_level=state.get("skill_level") or "Beginner")
    except Exception as exc:
        print(f"[Pedagogical 5a] Resource bridge fallback ({type(exc).__name__}): {exc}", flush=True)
        resources = query_resource_agent(
            search_topic,
            state.get("preferred_language") or "en",
            skill_level=state.get("skill_level") or "Beginner",
        )
        status = "ready" if resources else "unavailable"

    print(
        f"[Pedagogical 5a] Resource Agent returned {len(resources)} items (status={status}) in {time.perf_counter() - t0:.1f}s",
        flush=True,
    )
    return {
        "recommended_resources": resources,
        "resource_status": status,
        "status": "resources_coordinated",
    }


def node_generate_dynamic_response(state: TutoringState) -> Dict[str, Any]:
    """Stage 6: Synthesize purely dynamic, natural tutoring response with local Gemma 4 12B ONLY."""
    intent = state.get("intent") or "concept_explanation"
    lang = state.get("preferred_language") or "roman_urdu"
    skill = state.get("skill_level") or "Beginner"
    topic_type = state.get("topic_type") or "both"

    system_prompt = build_system_prompt(lang, skill, topic_type)
    user_prompt = build_dynamic_user_prompt(
        mode=intent,
        query=state.get("query") or "",
        topic=state.get("topic") or "",
        skill_level=skill,
        strengths=state.get("strengths") or [],
        weaknesses=state.get("weaknesses") or [],
        course_track=state.get("course_track") or "auto",
        evidence_block=state.get("context_str") or "",
        learner_memory=state.get("learner_memory"),
        prior_context=(state.get("prior_context") or "")[:3000],
        base_content=state.get("base_content") or "",
        resource_evidence=state.get("recommended_resources") or [],
    )

    print(f"[Pedagogical 6] Synthesizing dynamic '{intent}' ({lang}) with local {MODEL_NAME}...", flush=True)
    t0 = time.perf_counter()
    content, telemetry = call_gemma_12b(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
    )
    print(
        f"[Pedagogical 6] Generated {len(content)} chars in {time.perf_counter() - t0:.1f}s "
        f"({telemetry.get('tokens_per_sec', 0)} tok/s, backend={telemetry.get('backend', 'local')})",
        flush=True,
    )
    return {
        "response": content,
        "lesson_plan": content if intent in ("interactive_lesson", "study_plan") else None,
        "telemetry": telemetry,
        "status": "response_generated",
    }


def node_maintain_continuity(state: TutoringState) -> Dict[str, Any]:
    """Stage 7: Continuity logging."""
    student_id = state.get("learner_id") or state.get("student_id") or "stu_guest"
    update_learner_memory(
        student_id,
        {
            "intent": state.get("intent"),
            "topic": state.get("topic") or state.get("taxonomy_subtopic"),
            "evidence_sufficient": state.get("evidence_sufficient"),
            "max_rerank_score": state.get("max_rerank_score"),
        },
    )
    final_status = "refused" if state.get("status") == "refused_out_of_scope" else "completed"
    return {"status": final_status}


def build_pedagogical_graph():
    """Compile the unified conditional LangGraph Pedagogical Reasoning StateGraph."""
    graph = StateGraph(TutoringState)
    graph.add_node("receive_context", node_receive_context)
    graph.add_node("plan_pedagogy", node_plan_pedagogy)
    graph.add_node("retrieve_and_rerank", node_retrieve_and_rerank)
    graph.add_node("honest_refusal", node_honest_refusal)
    graph.add_node("request_memory", node_request_memory)
    graph.add_node("coordinate_resources", node_coordinate_resources)
    graph.add_node("generate_dynamic_response", node_generate_dynamic_response)
    graph.add_node("maintain_continuity", node_maintain_continuity)

    graph.add_edge(START, "receive_context")
    graph.add_edge("receive_context", "plan_pedagogy")
    graph.add_edge("plan_pedagogy", "retrieve_and_rerank")
    graph.add_conditional_edges(
        "retrieve_and_rerank",
        route_evidence_gate,
        {
            "honest_refusal": "honest_refusal",
            "request_memory": "request_memory",
        },
    )
    graph.add_edge("honest_refusal", "maintain_continuity")
    graph.add_conditional_edges(
        "request_memory",
        route_resources,
        {
            "coordinate_resources": "coordinate_resources",
            "generate_dynamic_response": "generate_dynamic_response",
        },
    )
    graph.add_edge("coordinate_resources", "generate_dynamic_response")
    graph.add_edge("generate_dynamic_response", "maintain_continuity")
    graph.add_edge("maintain_continuity", END)
    return graph.compile()


pedagogical_graph = build_pedagogical_graph()
