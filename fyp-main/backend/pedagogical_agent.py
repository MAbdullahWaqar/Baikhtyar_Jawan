"""Pedagogical Reasoning Agent — Dynamic Gemma 4 12B + LlamaIndex Hybrid RAG + BGE-M3 Reranker.

All generation strictly uses local Gemma 4 12B (via shared inference_gateway queue
or direct local Ollama). No hardcoded 9-section lesson template; all responses are
dynamically shaped to the learner's intent, skill level, topic type, LangMem learner
memory, and reranked curriculum evidence.
"""

from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional

from indexing.taxonomy_mapper import map_to_taxonomy
from llm_client import GEMMA_12B_MODEL, GATEWAY_BASE_URL, OLLAMA_BASE_URL, call_gemma_12b
from prompts.pedagogical_prompts import (
    build_dynamic_user_prompt,
    build_refusal_message,
    build_system_prompt,
)
from retrieval.hybrid_rerank_rag import HybridRerankRAG

MODEL_NAME = GEMMA_12B_MODEL

_RESOURCE_ASK_PHRASES = (
    "curriculum reference",
    "video do",
    "article chahiye",
    "resources do",
    "links do",
    "dhoond",
    "doondho",
)
_RESOURCE_ASK_WORDS = re.compile(
    r"\b(resources?|videos?|youtube|articles?|links?|materials?|references?|pdf)\b",
    re.IGNORECASE,
)


def user_asked_for_resources(text: str) -> bool:
    """True when the student explicitly asks for videos, articles, or links."""
    t = (text or "").strip()
    if not t:
        return False
    low = t.lower()
    if any(phrase in low for phrase in _RESOURCE_ASK_PHRASES):
        return True
    return bool(_RESOURCE_ASK_WORDS.search(t))


# =====================================================================
# TEAMMATE HOOKS (Uswa Khan — Resource Agent & Rashid — Memory Agent)
# =====================================================================

def query_resource_agent(
    topic: str,
    language: str = "en",
    skill_level: str = "Beginner",
) -> List[Dict[str, str]]:
    """HOOK FOR USWA (Resource Recommendation Agent)."""
    try:
        from resource_agent_bridge import fetch_resources

        resources = fetch_resources(topic, skill_level=skill_level)
        if resources:
            return resources
    except Exception as exc:
        print(f"[ResourceAgent] Fallback due to: {exc}", flush=True)

    clean_topic = (
        topic.replace("automotive vehicle workshop", "")
        .replace("how to diagnose", "")
        .strip()
        or "Automotive Electrical"
    )
    return [
        {
            "type": "Video",
            "title": f"Workshop Practical Guide: {clean_topic}",
            "source": "Automotive Technical Channel (YouTube)",
            "url": "https://www.youtube.com/results?search_query=" + clean_topic.replace(" ", "+"),
        },
        {
            "type": "Curriculum Reference",
            "title": "BTEC Vehicle Technology & Electrical Systems Specification",
            "source": "Pearson BTEC (Units 2, 7, 8, 9, 10)",
            "url": "https://qualifications.pearson.com",
        },
        {
            "type": "Article",
            "title": f"{clean_topic} Standard Diagnostic Procedure",
            "source": "NAVTTC / TEVTA Auto Electrician Manual",
            "url": "https://navttc.gov.pk",
        },
    ]


def fetch_learner_memory(student_id: str, query: str = "", db=None) -> Dict[str, Any]:
    """Fetch persistent learner profile & semantic facts via Rashid's LangMem MemoryService."""
    default = {
        "student_id": student_id,
        "completed_topics": [],
        "recurring_weaknesses": [],
        "profile": {},
        "facts": [],
        "memory_language": "unknown",
        "memory_status": "disabled",
        "interaction_count": 0,
    }
    if not student_id or student_id == "stu_guest":
        return default
    try:
        from tutor_memory import configured, tutor_memory

        if not configured():
            return default
        ctx = tutor_memory().context(student_id, query or "automotive electrical")
        profile_raw = ctx.profile.model_dump(mode="json", exclude_none=True) if ctx and getattr(ctx, "profile", None) else {}
        memory_language = profile_raw.pop("preferred_language", "unknown")
        profile = {
            k: (v[:200] if isinstance(v, str) else [str(x)[:160] for x in v[:4]] if isinstance(v, list) else v)
            for k, v in profile_raw.items()
        }
        facts = [
            {
                "kind": rec.memory.kind,
                "topic": str(rec.memory.topic)[:100],
                "content": str(rec.memory.content)[:280],
            }
            for rec in (getattr(ctx, "memories", None) or [])[:4]
        ]
        return {
            "student_id": student_id,
            "completed_topics": profile.get("completed_topics", []) if isinstance(profile.get("completed_topics"), list) else [],
            "recurring_weaknesses": profile.get("weaknesses", []) if isinstance(profile.get("weaknesses"), list) else [],
            "profile": profile,
            "facts": facts,
            "memory_language": memory_language,
            "memory_status": "ready",
            "interaction_count": len(facts),
        }
    except Exception as exc:
        print(f"[Memory] Learner memory unavailable ({type(exc).__name__}): {exc}", flush=True)
        default["memory_status"] = "unavailable"
        return default


def update_learner_memory(student_id: str, interaction: Dict[str, Any], db=None) -> None:
    """Continuity hook (durable Sparky exchanges are forwarded asynchronously via TutorArchive)."""
    return None


class PedagogicalReasoningAgent:
    """Direct programmatic facade over HybridRerankRAG + LangMem + Gemma 4 12B."""

    def __init__(self, rag: Optional[HybridRerankRAG] = None):
        self.rag = rag or HybridRerankRAG()
        self.model_name = GEMMA_12B_MODEL
        self.inference_url = GATEWAY_BASE_URL
        self.ollama_url = OLLAMA_BASE_URL

    def respond(
        self,
        *,
        mode: str,
        topic: str = "",
        query: str = "",
        student_profile: Optional[Dict[str, Any]] = None,
        course_track: str = "auto",
        prior_context: str = "",
        include_resources: bool = False,
    ) -> Dict[str, Any]:
        profile = student_profile or {}
        skill_level = profile.get("skillLevel") or profile.get("skill_level") or "Beginner"
        strengths = profile.get("strengths") or ["General electrical interest"]
        weaknesses = profile.get("weaknesses") or ["Multimeter usage"]
        language = profile.get("preferredLanguage") or profile.get("language") or "roman_urdu"
        student_id = profile.get("studentId") or profile.get("learnerId") or "stu_guest"

        search_q = (query or topic).strip()
        tax = map_to_taxonomy(topic or query, search_q)

        ret = self.rag.retrieve(
            query=search_q,
            top_k=5,
            level=skill_level,
            course_track=course_track,
        )
        items = ret["items"]

        if not ret["evidence_sufficient"]:
            refusal = build_refusal_message(search_q, language)
            return {
                "mode": mode,
                "topic": topic,
                "query": query,
                "skill_level": skill_level,
                "language": language,
                "response": refusal,
                "evidence_sufficient": False,
                "max_rerank_score": ret["max_score"],
                "retrieved_sources": [],
                "recommended_resources": [],
                "telemetry": {"model": self.model_name, "refused": True},
            }

        evidence_block = self.rag.format_for_prompt(items)
        memory = fetch_learner_memory(student_id, search_q)
        system_prompt = build_system_prompt(language, skill_level, tax["topic_type"])
        user_prompt = build_dynamic_user_prompt(
            mode=mode,
            query=query,
            topic=topic,
            skill_level=skill_level,
            strengths=strengths,
            weaknesses=weaknesses,
            course_track=course_track,
            evidence_block=evidence_block,
            learner_memory=memory,
            prior_context=prior_context,
        )

        t0 = time.perf_counter()
        content, telemetry = call_gemma_12b(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        )
        print(
            f"[PedagogicalAgent] {mode} synthesized by {self.model_name} in {time.perf_counter() - t0:.1f}s "
            f"({telemetry.get('tokens_per_sec', 0)} tok/s)",
            flush=True,
        )

        resources: List[Dict[str, str]] = []
        if include_resources or user_asked_for_resources(query):
            resources = query_resource_agent(topic or query, language, skill_level=skill_level)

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

        return {
            "mode": mode,
            "topic": topic,
            "query": query,
            "skill_level": skill_level,
            "language": language,
            "response": content,
            "evidence_sufficient": True,
            "max_rerank_score": ret["max_score"],
            "retrieved_sources": sources,
            "recommended_resources": resources,
            "telemetry": telemetry,
        }
