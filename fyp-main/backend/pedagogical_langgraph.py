import os
import json
import time
import requests
from typing import TypedDict, List, Dict, Any, Optional, Literal
from langgraph.graph import StateGraph, START, END
from unified_rag import UnifiedRAG
from pedagogical_agent import (
    BASE_PEDAGOGICAL_SYSTEM_PROMPT,
    LESSON_PLAN_PROMPT_TEMPLATE,
    EXPLANATION_PROMPT_TEMPLATE,
    FOLLOW_UP_PROMPT_TEMPLATE,
    query_resource_agent_comparison,
    user_asked_for_resources,
    fetch_learner_memory,
    update_learner_memory,
    OLLAMA_BASE_URL,
    MODEL_NAME
)

# =====================================================================
# 1. LANGGRAPH STATE DEFINITION (TutoringState)
# =====================================================================

class TutoringState(TypedDict, total=False):
    # Inputs (from Module 1 & User)
    student_id: str
    query: str
    topic: str
    skill_level: str          # "Beginner" | "Intermediate" | "Advanced"
    strengths: List[str]
    weaknesses: List[str]
    preferred_language: str    # "roman_urdu" | "en" | "ur"
    is_follow_up: bool
    prior_context: str
    include_resources: bool

    # Intermediate Agentic States
    intent: str               # "lesson_plan" | "concept_explanation" | "diagnostic_troubleshooting" | "follow_up"
    retrieved_items: List[Dict[str, Any]]
    context_str: str
    learner_memory: Dict[str, Any]

    # Final Outputs
    response: str
    lesson_plan: Optional[str]
    retrieved_sources: List[Dict[str, str]]
    recommended_resources: List[Dict[str, str]]
    recommended_resources_tavily: List[Dict[str, str]]
    recommended_resources_qwen: List[Dict[str, str]]
    resource_latency_tavily_s: Optional[float]
    resource_latency_qwen_s: Optional[float]
    status: str

# =====================================================================
# 2. LOCAL GEMMA INFERENCE HELPER
# =====================================================================

def call_local_gemma(prompt: str, system_prompt: str) -> str:
    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "system": system_prompt,
        "stream": False,
        "options": {
            "temperature": 0.3,
            "top_p": 0.85,
            "repeat_penalty": 1.2,
            "num_ctx": 4096,
            "num_predict": 2500
        }
    }
    try:
        resp = requests.post(f"{OLLAMA_BASE_URL}/api/generate", json=payload, timeout=180)
        resp.raise_for_status()
        return resp.json().get("response", "").strip()
    except Exception as e:
        return f"Error communicating with local Gemma model ({MODEL_NAME}): {str(e)}"

# =====================================================================
# 3. GRAPH NODES (Matching Proposal Section 5)
# =====================================================================

# Global RAG instance
_rag_instance = None
def get_rag():
    global _rag_instance
    if _rag_instance is None:
        _rag_instance = UnifiedRAG()
    return _rag_instance

def node_receive_context(state: TutoringState) -> Dict[str, Any]:
    """Stage 1: Ingest and sanitize student profile and context."""
    skill = state.get("skill_level") or "Beginner"
    lang = state.get("preferred_language") or "roman_urdu"
    strengths = state.get("strengths") or ["General interest"]
    weaknesses = state.get("weaknesses") or ["Multimeter usage"]
    
    return {
        "skill_level": skill,
        "preferred_language": lang,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "status": "context_received"
    }

def node_classify_intent(state: TutoringState) -> Dict[str, Any]:
    """Stage 2: Classify tutoring intent."""
    topic = state.get("topic", "").strip()
    query = state.get("query", "").strip()

    if state.get("is_follow_up"):
        intent = "follow_up"
    elif topic and not query:
        intent = "lesson_plan"
    elif any(k in query.lower() for k in ["fault", "click", "not start", "troubleshoot", "check", "kharab", "sound", "problem"]):
        intent = "diagnostic_troubleshooting"
    else:
        intent = "concept_explanation"

    return {"intent": intent, "status": "intent_classified"}

def node_retrieve_knowledge(state: TutoringState) -> Dict[str, Any]:
    """Stage 3: Vector retrieval from persistent BTEC + Curated knowledge base."""
    rag = get_rag()
    intent = state.get("intent")
    if intent == "lesson_plan":
        target_query = state.get("topic") or ""
    elif intent == "follow_up":
        target_query = " ".join(
            part for part in (state.get("topic") or "", state.get("query") or "") if part
        ).strip()
    else:
        target_query = state.get("query") or ""
    level = state.get("skill_level", "Beginner")

    items = rag.retrieve(query=target_query, top_k=5, level=level)
    context_str = rag.format_for_prompt(items)
    sources = [
        {"source": it["metadata"].get("source", "Curriculum"), "topic": it["metadata"].get("topic", "Automotive")}
        for it in items
    ]

    return {
        "retrieved_items": items,
        "context_str": context_str,
        "retrieved_sources": sources,
        "status": "knowledge_retrieved"
    }

def node_request_memory(state: TutoringState) -> Dict[str, Any]:
    """Stage 4: Query Learner-Memory Agent (Rashid's hook)."""
    student_id = state.get("student_id", "guest_student")
    memory = fetch_learner_memory(student_id)
    return {"learner_memory": memory, "status": "memory_requested"}

def node_generate_grounded_response(state: TutoringState) -> Dict[str, Any]:
    """Stage 5: Synthesize grounded response using Qwen3-4B instruction backbone."""
    intent = state.get("intent", "concept_explanation")
    lang = state.get("preferred_language", "roman_urdu")
    skill_level = state.get("skill_level", "Beginner")
    context = state.get("context_str", "")
    strengths = ", ".join(state.get("strengths", []))
    weaknesses = ", ".join(state.get("weaknesses", []))

    if lang in ["roman_urdu", "roman"]:
        lang_instruction = "fluent Roman Urdu (Latin script Urdu) while strictly preserving all technical automotive terms in English (e.g. alternator, starter motor, multimeter, voltage drop, DTC)"
    elif lang in ["ur", "urdu"]:
        lang_instruction = "standard Urdu script (اردو)"
    else:
        lang_instruction = "clear technical English"

    if intent == "follow_up":
        query = state.get("query", "")
        prior = (state.get("prior_context") or "")[:2500]
        prompt = FOLLOW_UP_PROMPT_TEMPLATE.format(
            prior_context=prior or "(no previous tutor output)",
            query=query,
            skill_level=skill_level,
            weaknesses=weaknesses,
            language=lang,
            context=context,
            language_instruction=lang_instruction
        )
        t0 = time.perf_counter()
        content = call_local_gemma(prompt, BASE_PEDAGOGICAL_SYSTEM_PROMPT)
        print(f"[Tutor] Follow-up generated in {time.perf_counter() - t0:.1f}s")
        return {"response": content, "status": "response_generated"}
    elif intent == "lesson_plan":
        topic = state.get("topic", "Automotive Electrical Principles")
        prompt = LESSON_PLAN_PROMPT_TEMPLATE.format(
            topic=topic,
            skill_level=skill_level,
            strengths=strengths,
            weaknesses=weaknesses,
            language=lang,
            context=context,
            language_instruction=lang_instruction
        )
        t0 = time.perf_counter()
        content = call_local_gemma(prompt, BASE_PEDAGOGICAL_SYSTEM_PROMPT)
        print(f"[Tutor] Lesson plan generated in {time.perf_counter() - t0:.1f}s")
        return {"lesson_plan": content, "response": content, "status": "response_generated"}
    else:
        query = state.get("query", "")
        prompt = EXPLANATION_PROMPT_TEMPLATE.format(
            query=query,
            skill_level=skill_level,
            weaknesses=weaknesses,
            language=lang,
            context=context,
            language_instruction=lang_instruction
        )
        t0 = time.perf_counter()
        content = call_local_gemma(prompt, BASE_PEDAGOGICAL_SYSTEM_PROMPT)
        print(f"[Tutor] Explanation generated in {time.perf_counter() - t0:.1f}s")
        return {"response": content, "status": "response_generated"}

def node_coordinate_resources(state: TutoringState) -> Dict[str, Any]:
    """Stage 6: Coordinate external educational resources (Uswa's hook).

    First lesson / diagnostic turn always fetches resources.
    Follow-ups skip the resource agent unless the student asks for videos,
    articles, or links (or include_resources is explicitly true).
    """
    is_follow = bool(state.get("is_follow_up"))
    query = state.get("query") or ""
    wants = bool(state.get("include_resources")) or user_asked_for_resources(query)
    if is_follow and not wants:
        print("[Tutor] Follow-up: skipped resource agent (not requested)")
        return {
            "recommended_resources": [],
            "recommended_resources_tavily": [],
            "recommended_resources_qwen": [],
            "resource_latency_tavily_s": None,
            "resource_latency_qwen_s": None,
            "status": "resources_skipped",
        }

    t0 = time.perf_counter()
    intent = state.get("intent") or ""
    topic = (state.get("topic") or query or "Automotive Electrical").strip()
    if intent in ("diagnostic_troubleshooting", "concept_explanation", "follow_up"):
        topic = f"{topic} automotive diagnostic troubleshooting how to diagnose"
    skill = state.get("skill_level", "Beginner")
    comparison = query_resource_agent_comparison(topic, skill_level=skill)
    tavily_items = comparison.get("tavily_only_resources") or []
    qwen_items = comparison.get("qwen_tavily_resources") or []
    tavily_s = comparison.get("tavily_only_latency_s")
    qwen_s = comparison.get("qwen_tavily_latency_s")
    wall = time.perf_counter() - t0
    print(
        f"[Tutor] Resources generated in {wall:.1f}s wall "
        f"(tavily-only {tavily_s}s / {len(tavily_items)} items, "
        f"qwen+tavily {qwen_s}s / {len(qwen_items)} items)"
    )
    return {
        "recommended_resources": qwen_items or tavily_items,
        "recommended_resources_tavily": tavily_items,
        "recommended_resources_qwen": qwen_items,
        "resource_latency_tavily_s": tavily_s,
        "resource_latency_qwen_s": qwen_s,
        "status": "resources_coordinated",
    }

def node_maintain_continuity(state: TutoringState) -> Dict[str, Any]:
    """Stage 7: Maintain session continuity and log interaction."""
    student_id = state.get("student_id", "guest_student")
    interaction = {
        "intent": state.get("intent"),
        "query": state.get("query") or state.get("topic"),
        "status": "completed"
    }
    update_learner_memory(student_id, interaction)
    return {"status": "completed"}

# =====================================================================
# 4. COMPOSE LANGGRAPH WORKFLOW
# =====================================================================

def build_pedagogical_graph() -> StateGraph:
    graph = StateGraph(TutoringState)

    # Register nodes
    graph.add_node("receive_context", node_receive_context)
    graph.add_node("classify_intent", node_classify_intent)
    graph.add_node("retrieve_knowledge", node_retrieve_knowledge)
    graph.add_node("request_memory", node_request_memory)
    graph.add_node("generate_response", node_generate_grounded_response)
    graph.add_node("coordinate_resources", node_coordinate_resources)
    graph.add_node("maintain_continuity", node_maintain_continuity)

    # Define linear execution flow matching proposal
    graph.add_edge(START, "receive_context")
    graph.add_edge("receive_context", "classify_intent")
    graph.add_edge("classify_intent", "retrieve_knowledge")
    graph.add_edge("retrieve_knowledge", "request_memory")
    graph.add_edge("request_memory", "generate_response")
    graph.add_edge("generate_response", "coordinate_resources")
    graph.add_edge("coordinate_resources", "maintain_continuity")
    graph.add_edge("maintain_continuity", END)

    return graph.compile()

# Global compiled graph
pedagogical_graph = build_pedagogical_graph()

if __name__ == "__main__":
    print("LangGraph Pedagogical Workflow compiled successfully!")
