"""LangGraph Pedagogical Reasoning Workflow (True Conditional Orchestration).

Pipeline:
  START
   -> 1. receive_context      (sanitize Module 1 profile & track)
   -> 2. plan_pedagogy        (classify dynamic mode + topic_type + taxonomy)
   -> 3. retrieve_and_rerank  (LlamaIndex Parent-Child + BGE-M3 Dense + BM25 RRF + Auto-Merging + BGE Reranker)
   -> [Conditional Evidence Gate]
        |-- insufficient evidence -> honest_refusal -> maintain_continuity -> END
        |-- sufficient evidence   -> 4. request_memory -> 5. generate_dynamic_response (Gemma 4 12B ONLY)
                                  -> [Conditional Resource Router]
                                       |-- needed     -> 6. coordinate_resources -> maintain_continuity -> END
                                       |-- not needed -> maintain_continuity -> END
"""

from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Literal, Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from indexing.taxonomy_mapper import map_to_taxonomy
from llm_client import GEMMA_12B_MODEL, OLLAMA_BASE_URL, call_gemma_12b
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
from retrieval.hybrid_rerank_rag import HybridRerankRAG

MODEL_NAME = GEMMA_12B_MODEL


class TutoringState(TypedDict, total=False):
    # Inputs (from Module 1 & Frontend)
    student_id: str
    query: str
    topic: str
    requested_mode: str          # optional explicit hint: interactive_lesson | guided_diagnosis | concept_explanation | study_plan | follow_up
    course_track: str            # auto | tevta_3m | tevta_6m | tevta_1yr | navttc_3m | navttc_6m | btec_l2 | btec_l3
    skill_level: str             # Beginner | Intermediate | Advanced
    strengths: List[str]
    weaknesses: List[str]
    preferred_language: str      # roman_urdu | en | ur
    is_follow_up: bool
    prior_context: str
    include_resources: bool

    # Intermediate Agentic States
    intent: str                  # interactive_lesson | guided_diagnosis | concept_explanation | study_plan | follow_up
    topic_type: str              # theory | practical | both
    taxonomy_subtopic: str
    retrieved_items: List[Dict[str, Any]]
    context_str: str
    evidence_sufficient: bool
    max_rerank_score: float
    expanded_query: str
    retrieval_ms: float
    learner_memory: Dict[str, Any]

    # Final Outputs
    response: str
    lesson_plan: Optional[str]   # kept for backward API compatibility (same dynamic content)
    retrieved_sources: List[Dict[str, Any]]
    recommended_resources: List[Dict[str, str]]
    telemetry: Dict[str, Any]
    status: str


_rag_instance: Optional[HybridRerankRAG] = None


def get_rag() -> HybridRerankRAG:
    global _rag_instance
    if _rag_instance is None:
        _rag_instance = HybridRerankRAG()
    return _rag_instance


def set_rag(instance: HybridRerankRAG) -> None:
    """Allow tests or evaluation scripts to inject a configured RAG instance."""
    global _rag_instance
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


def node_receive_context(state: TutoringState) -> Dict[str, Any]:
    """Stage 1: Sanitize and normalize student profile and inputs."""
    raw_skill = (state.get("skill_level") or "Beginner").strip().lower()
    skill = (
        "Beginner"
        if raw_skill in ("beginner", "easy", "basic")
        else ("Advanced" if raw_skill in ("advanced", "hard") else "Intermediate")
    )
    raw_lang = (state.get("preferred_language") or "roman_urdu").strip().lower()
    if raw_lang in ("roman_urdu", "roman", "roman urdu"):
        lang = "roman_urdu"
    elif raw_lang in ("ur", "urdu"):
        lang = "ur"
    else:
        lang = "en"

    strengths = [s.strip() for s in (state.get("strengths") or []) if isinstance(s, str) and s.strip()]
    weaknesses = [w.strip() for w in (state.get("weaknesses") or []) if isinstance(w, str) and w.strip()]
    track = (state.get("course_track") or "auto").strip().lower()

    print(
        f"[Pedagogical 1] Context: skill={skill} lang={lang} track={track} weaknesses={weaknesses}",
        flush=True,
    )
    return {
        "skill_level": skill,
        "preferred_language": lang,
        "course_track": track,
        "strengths": strengths or ["General automotive interest"],
        "weaknesses": weaknesses or ["Multimeter usage"],
        "recommended_resources": [],
        "retrieved_sources": [],
        "status": "context_received",
    }


def node_plan_pedagogy(state: TutoringState) -> Dict[str, Any]:
    """Stage 2: Classify dynamic pedagogical mode and curriculum topic type."""
    topic = (state.get("topic") or "").strip()
    query = (state.get("query") or "").strip()
    req_mode = (state.get("requested_mode") or "").strip().lower()
    combined = f"{topic} {query}".strip()

    if state.get("is_follow_up") or req_mode == "follow_up":
        intent = "follow_up"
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

    tax = map_to_taxonomy(topic or query, combined)
    print(
        f"[Pedagogical 2] Mode='{intent}' | Taxonomy='{tax['taxonomy_subtopic']}' ({tax['topic_type']})",
        flush=True,
    )
    return {
        "intent": intent,
        "topic_type": tax["topic_type"],
        "taxonomy_subtopic": tax["taxonomy_subtopic"],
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
    print(
        f"[Pedagogical 3] Retrieved {len(items)} reranked blocks in {res['latency_ms']:.0f}ms "
        f"(max_score={res['max_score']:.3f}, sufficient={res['evidence_sufficient']})",
        flush=True,
    )
    return {
        "retrieved_items": items,
        "context_str": context_str,
        "retrieved_sources": sources,
        "evidence_sufficient": bool(res["evidence_sufficient"]),
        "max_rerank_score": float(res["max_score"]),
        "expanded_query": res["expanded_query"],
        "retrieval_ms": float(res["latency_ms"]),
        "status": "knowledge_retrieved",
    }


def route_evidence_gate(state: TutoringState) -> Literal["honest_refusal", "request_memory"]:
    """Conditional edge: refuse honestly if reranker finds no grounded curriculum evidence."""
    if not state.get("evidence_sufficient", False):
        # Allow follow-ups that already have valid prior tutoring context to still answer conversationally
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
        "telemetry": {"model": MODEL_NAME, "refused": True, "max_rerank_score": state.get("max_rerank_score", 0.0)},
        "status": "refused_out_of_scope",
    }


def node_request_memory(state: TutoringState) -> Dict[str, Any]:
    """Stage 4: Query Learner-Memory Agent (Rashid's hook)."""
    student_id = state.get("student_id") or "stu_guest"
    memory = fetch_learner_memory(student_id)
    print(f"[Pedagogical 4] Learner memory fetched for student='{student_id}'", flush=True)
    return {"learner_memory": memory, "status": "memory_requested"}


def node_generate_dynamic_response(state: TutoringState) -> Dict[str, Any]:
    """Stage 5: Synthesize purely dynamic, natural tutoring response with local Gemma 4 12B ONLY."""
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
    )

    print(f"[Pedagogical 5] Synthesizing dynamic '{intent}' with local {MODEL_NAME}...", flush=True)
    t0 = time.perf_counter()
    content, telemetry = call_gemma_12b(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
    )
    print(
        f"[Pedagogical 5] Generated {len(content)} chars in {time.perf_counter() - t0:.1f}s "
        f"({telemetry.get('tokens_per_sec', 0)} tok/s)",
        flush=True,
    )
    return {
        "response": content,
        "lesson_plan": content if intent in ("interactive_lesson", "study_plan") else None,
        "telemetry": telemetry,
        "status": "response_generated",
    }


def route_resources(state: TutoringState) -> Literal["coordinate_resources", "maintain_continuity"]:
    """Conditional edge: invoke external Resource Agent ONLY when requested or explicitly asked."""
    is_follow = bool(state.get("is_follow_up")) or state.get("intent") == "follow_up"
    explicitly_asked = user_asked_for_resources(state.get("query") or "")
    include_flag = bool(state.get("include_resources"))
    if is_follow and not explicitly_asked:
        return "maintain_continuity"
    if not include_flag and not explicitly_asked:
        return "maintain_continuity"
    return "coordinate_resources"


def node_coordinate_resources(state: TutoringState) -> Dict[str, Any]:
    """Stage 6: Coordinate external educational resources (Uswa's hook)."""
    t0 = time.perf_counter()
    intent = state.get("intent") or ""
    topic = (state.get("topic") or state.get("query") or state.get("taxonomy_subtopic") or "Automotive Electrical").strip()
    if intent == "guided_diagnosis":
        topic = f"{topic} automotive diagnostic troubleshooting"
    lang = state.get("preferred_language", "en")
    skill = state.get("skill_level", "Beginner")
    resources = query_resource_agent(topic, lang, skill_level=skill)
    print(f"[Pedagogical 6] Coordinated {len(resources)} resources in {time.perf_counter() - t0:.1f}s", flush=True)
    return {"recommended_resources": resources, "status": "resources_coordinated"}


def node_maintain_continuity(state: TutoringState) -> Dict[str, Any]:
    """Stage 7: Commit interaction metadata to learner memory."""
    student_id = state.get("student_id") or "stu_guest"
    interaction = {
        "intent": state.get("intent"),
        "topic": state.get("topic") or state.get("query"),
        "taxonomy_subtopic": state.get("taxonomy_subtopic"),
        "evidence_sufficient": state.get("evidence_sufficient"),
        "status": "completed",
    }
    update_learner_memory(student_id, interaction)
    return {"status": "completed"}


def build_pedagogical_graph():
    graph = StateGraph(TutoringState)

    graph.add_node("receive_context", node_receive_context)
    graph.add_node("plan_pedagogy", node_plan_pedagogy)
    graph.add_node("retrieve_and_rerank", node_retrieve_and_rerank)
    graph.add_node("honest_refusal", node_honest_refusal)
    graph.add_node("request_memory", node_request_memory)
    graph.add_node("generate_response", node_generate_dynamic_response)
    graph.add_node("coordinate_resources", node_coordinate_resources)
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
    graph.add_edge("request_memory", "generate_response")

    graph.add_conditional_edges(
        "generate_response",
        route_resources,
        {
            "coordinate_resources": "coordinate_resources",
            "maintain_continuity": "maintain_continuity",
        },
    )
    graph.add_edge("coordinate_resources", "maintain_continuity")
    graph.add_edge("maintain_continuity", END)

    return graph.compile()


if __name__ == "__main__":
    g = build_pedagogical_graph()
    print("Conditional LangGraph Pedagogical Workflow compiled successfully!")
