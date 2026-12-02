import os
import json
import re
import time
import requests
from typing import List, Dict, Any, Optional, Literal
from unified_rag import UnifiedRAG

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
MODEL_NAME = os.getenv("LOCAL_MODEL_NAME", "gemma4:e2b")

# =====================================================================
# SYSTEM PROMPTS FOR PEDAGOGICAL AGENT
# =====================================================================

BASE_PEDAGOGICAL_SYSTEM_PROMPT = """You are an expert Auto Electrician Master Instructor and Pedagogical Reasoning Agent.
Your role is to teach vocational trainees automotive electrical systems, practical workshop diagnosis, and repair.

CRITICAL LANGUAGE INSTRUCTION FOR ROMAN URDU:
- You must write EXCLUSIVELY in the standard English Latin alphabet (A-Z characters).
- ABSOLUTELY FORBIDDEN: Do NOT use Devanagari script (NO हिंदी/देवनागरी letters).
- ABSOLUTELY FORBIDDEN: Do NOT use Arabic script (NO اردو letters).
- Write in natural Pakistani Roman Urdu (Latin script Urdu) with English technical terms preserved.
- Example:
  "Aaj hum car battery ka resting voltage test karna seekhenge. Sab se pehle hood open karein aur battery locate karein. Multimeter ko 20V DC scale par set karein. Red probe ko positive (+) terminal par aur black probe ko negative (-) terminal par lagayein. Agar reading 12.6V hai, toh battery fully charged hai."

PEDAGOGICAL RULES:
1. STRICT TECHNICAL GROUNDING:
   - Base all instructions, voltage numbers, and diagnostics ONLY on the provided RETRIEVED CURRICULUM CONTEXT.
   - If context is missing, say: "Yeh technical detail curriculum context mein mojood nahi hai."
2. ADAPT TO STUDENT LEVEL:
   - Beginner: Simple analogies, basic safety, step-by-step tool guidance.
   - Intermediate: Component testing, multimeter measurement tables, circuit tracing.
   - Advanced: DTC codes, oscilloscope waveforms, ECU diagnosis, root-cause failure trees.
"""

LESSON_PLAN_PROMPT_TEMPLATE = """Generate a comprehensive 9-Section Structured Lesson Plan on the topic: "{topic}".

STUDENT PROFILE (from Module 1):
- Skill Level: {skill_level}
- Strengths: {strengths}
- Weaknesses: {weaknesses}
- Language: {language}

RETRIEVED CURRICULUM CONTEXT:
{context}

MANDATORY 9-SECTION STRUCTURE:
Output the lesson plan using EXACTLY these 9 markdown headings:
# 1. Lesson Title
## 2. Learning Objectives (Use Bloom's Taxonomy verbs matching {skill_level})
## 3. Prerequisites
## 4. Lesson Content (Detailed technical concepts grounded in context)
## 5. Practical Workshop Steps (Step-by-step hands-on diagnostic/repair procedure)
## 6. Key Terms (List with English term and definition/explanation)
## 7. Quick Check Questions (3 self-test diagnostic/conceptual questions)
## 8. Summary
## 9. Suggested Next Topics

Ensure the output is written in {language_instruction}.
"""

EXPLANATION_PROMPT_TEMPLATE = """The student asks: "{query}"

STUDENT PROFILE:
- Skill Level: {skill_level}
- Weaknesses to address: {weaknesses}
- Language: {language}

RETRIEVED CURRICULUM CONTEXT:
{context}

Provide a clear, pedagogical response grounded in the retrieved context. 
If diagnosing a fault, structure your guidance as:
1. Understanding the Symptom
2. Safety & Required Tools
3. Step-by-Step Workshop Checks
4. Common Mistakes to Avoid

Written in {language_instruction}.
"""

FOLLOW_UP_PROMPT_TEMPLATE = """The student is asking a FOLLOW-UP question after a previous tutoring turn.
Answer ONLY the follow-up. Do not regenerate the full lesson or repeat the previous answer.

PREVIOUS TUTOR OUTPUT (use as conversation context):
{prior_context}

FOLLOW-UP QUESTION:
{query}

STUDENT PROFILE:
- Skill Level: {skill_level}
- Weaknesses to address: {weaknesses}
- Language: {language}

RETRIEVED CURRICULUM CONTEXT:
{context}

Provide a clear, pedagogical follow-up answer grounded in the retrieved context and the previous turn.
Written in {language_instruction}.
"""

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
    """True when the student explicitly wants videos, articles, or links."""
    t = (text or "").strip()
    if not t:
        return False
    low = t.lower()
    if any(phrase in low for phrase in _RESOURCE_ASK_PHRASES):
        return True
    return bool(_RESOURCE_ASK_WORDS.search(t))

# =====================================================================
# TEAMMATE HOOKS (Ready for Uswa and Rashid)
# =====================================================================

def query_resource_agent(topic: str, language: str = "en", skill_level: str = "Beginner") -> List[Dict[str, str]]:
    """
    HOOK FOR USWA (Resource Recommendation Agent):
    Same signature the LangGraph node already calls: query_resource_agent(topic, language).
    Optional skill_level uses Module 1 when the caller has it; otherwise Beginner.
    Returns Video / Curriculum Reference / Article for the demo tab.
    """
    try:
        from resource_agent_bridge import fetch_resources
        resources = fetch_resources(topic, skill_level=skill_level)
        if resources:
            return resources
    except Exception as e:
        print(f"[ResourceAgent] Fallback due to: {e}")

    clean_topic = topic.replace("automotive vehicle workshop", "").replace("how to diagnose", "").strip() or "Automotive Electrical"
    return [
        {
            "type": "Video",
            "title": f"Workshop Practical Guide: {clean_topic}",
            "source": "Automotive Technical Channel (YouTube)",
            "url": "https://www.youtube.com/results?search_query=" + clean_topic.replace(" ", "+")
        },
        {
            "type": "Curriculum Reference",
            "title": "BTEC International Vehicle Technology & Electrical Principles",
            "source": "BTEC Specification (Unit 8)",
            "url": "https://qualifications.pearson.com"
        },
        {
            "type": "Article",
            "title": f"{clean_topic} Standard Diagnostic Procedure",
            "source": "NAVTTC / TEVTA Auto Electrician Manual",
            "url": "https://navttc.gov.pk"
        }
    ]

def fetch_learner_memory(student_id: str, db=None) -> Dict[str, Any]:
    """
    HOOK FOR RASHID (Learner-Memory Agent):
    Fetches historical interactions, recurring difficulties, and memory tokens.
    """
    # Default initial memory profile
    return {
        "student_id": student_id,
        "completed_topics": [],
        "recurring_weaknesses": [],
        "interaction_count": 0
    }

def update_learner_memory(student_id: str, interaction: Dict[str, Any], db=None):
    """
    HOOK FOR RASHID (Learner-Memory Agent):
    Records learner interaction for long-term memory consolidation.
    """
    pass


# =====================================================================
# PEDAGOGICAL REASONING AGENT CLASS
# =====================================================================

class PedagogicalReasoningAgent:
    def __init__(self, rag: Optional[UnifiedRAG] = None):
        self.rag = rag or UnifiedRAG()
        self.ollama_url = f"{OLLAMA_BASE_URL}/api/generate"
        self.model_name = MODEL_NAME

    def _get_language_instruction(self, lang: str) -> str:
        l = (lang or "roman_urdu").lower()
        if l in ["roman_urdu", "roman urdu", "roman"]:
            return "fluent Roman Urdu (Latin script Urdu) while preserving all technical automotive terms in English (e.g. alternator, starter motor, multimeter, voltage drop, DTC)"
        elif l in ["ur", "urdu"]:
            return "Urdu script (اردو)"
        else:
            return "clear, professional English"

    def _call_llm(self, prompt: str, system_prompt: str) -> str:
        """Call local Gemma 4 E2B instruction model via Ollama."""
        payload = {
            "model": self.model_name,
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
            resp = requests.post(self.ollama_url, json=payload, timeout=180)
            resp.raise_for_status()
            data = resp.json()
            return data.get("response", "").strip()
        except Exception as e:
            return f"Error connecting to local LLM ({self.model_name}): {str(e)}"

    def generate_lesson_plan(
        self,
        topic: str,
        student_profile: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate a personalized 9-section lesson plan.
        """
        skill_level = student_profile.get("skillLevel") or student_profile.get("skill_level", "Beginner")
        strengths = ", ".join(student_profile.get("strengths", ["General interest"]))
        weaknesses = ", ".join(student_profile.get("weaknesses", ["Multimeter usage"]))
        language = student_profile.get("preferredLanguage") or student_profile.get("language", "roman_urdu")

        # 1. Retrieve domain knowledge from unified RAG (BTEC + Datasets)
        retrieved_items = self.rag.retrieve(query=topic, top_k=5, level=skill_level)
        context_str = self.rag.format_for_prompt(retrieved_items)

        # 2. Build prompt
        lang_instruction = self._get_language_instruction(language)
        user_prompt = LESSON_PLAN_PROMPT_TEMPLATE.format(
            topic=topic,
            skill_level=skill_level,
            strengths=strengths,
            weaknesses=weaknesses,
            language=language,
            context=context_str,
            language_instruction=lang_instruction
        )

        # 3. Call local Gemma model
        t0 = time.perf_counter()
        content = self._call_llm(user_prompt, BASE_PEDAGOGICAL_SYSTEM_PROMPT)
        print(f"[Tutor] Lesson plan generated in {time.perf_counter() - t0:.1f}s")

        # 4. Query Resource Agent Hook (for Uswa)
        t1 = time.perf_counter()
        recommended_resources = query_resource_agent(topic, language, skill_level=skill_level)
        print(f"[Tutor] Resources generated in {time.perf_counter() - t1:.1f}s ({len(recommended_resources)} items)")

        return {
            "topic": topic,
            "skill_level": skill_level,
            "language": language,
            "lesson_plan": content,
            "retrieved_sources": [
                {"source": it["metadata"].get("source"), "topic": it["metadata"].get("topic")}
                for it in retrieved_items
            ],
            "recommended_resources": recommended_resources
        }

    def explain_concept(
        self,
        query: str,
        student_profile: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Provide adaptive concept explanation or diagnostic troubleshooting.
        """
        skill_level = student_profile.get("skillLevel") or student_profile.get("skill_level", "Beginner")
        weaknesses = ", ".join(student_profile.get("weaknesses", ["None noted"]))
        language = student_profile.get("preferredLanguage") or student_profile.get("language", "roman_urdu")

        # 1. Retrieve grounded context
        retrieved_items = self.rag.retrieve(query=query, top_k=4, level=skill_level)
        context_str = self.rag.format_for_prompt(retrieved_items)

        # 2. Build prompt
        lang_instruction = self._get_language_instruction(language)
        user_prompt = EXPLANATION_PROMPT_TEMPLATE.format(
            query=query,
            skill_level=skill_level,
            weaknesses=weaknesses,
            language=language,
            context=context_str,
            language_instruction=lang_instruction
        )

        # 3. Call local Gemma
        response_text = self._call_llm(user_prompt, BASE_PEDAGOGICAL_SYSTEM_PROMPT)

        # 4. Resource Agent: diagnostic / troubleshooting videos and articles
        recommended_resources = query_resource_agent(
            f"{query} automotive diagnostic troubleshooting how to diagnose",
            language,
            skill_level=skill_level,
        )

        return {
            "query": query,
            "skill_level": skill_level,
            "language": language,
            "response": response_text,
            "retrieved_sources": [
                {"source": it["metadata"].get("source"), "topic": it["metadata"].get("topic")}
                for it in retrieved_items
            ],
            "recommended_resources": recommended_resources,
        }

if __name__ == "__main__":
    agent = PedagogicalReasoningAgent()
    print("Pedagogical Reasoning Agent initialized successfully!")
