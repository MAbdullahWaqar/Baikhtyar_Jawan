"""Dynamic Pedagogical Prompts for Gemma 4 12B (Purely Dynamic — No Hardcoded Templates).

Key design guarantees:
1. NO rigid 9-section numbered template. Structure adapts organically to the student's
   intent, skill level, topic type (theory vs. practical), and retrieved curriculum evidence.
2. Zero meta-leakage: the tutor never mentions "retrieved context", "chunks", "RAG", or
   "Source 1 says" — it speaks like an experienced Pakistani master auto-electrician
   while cleanly attaching compact inline citation tags like `[TEVTA 6M, p.7]`.
3. Strict multilingual & Roman Urdu script discipline (0% Devanagari, 0% stray Arabic
   when writing Roman Urdu; English technical terms preserved).
4. Built-in workshop safety guardrails for battery, SRS/airbag, ignition, and ECU hazards.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

SAFETY_KEYWORDS = (
    "battery", "acid", "hydrogen", "jump start", "srs", "airbag", "clock spring",
    "ignition coil", "high voltage", "hybrid", "ecu", "ecm", "short circuit",
    "fuel", "petrol", "cng", "spark", "بیٹری", "ایئر بیگ", "فیول",
)


def language_directive(preferred_language: str) -> str:
    lang = (preferred_language or "roman_urdu").strip().lower()
    if lang in ("roman_urdu", "roman", "roman urdu"):
        return (
            "Write in natural, conversational Pakistani Roman Urdu using ONLY the English Latin alphabet (A-Z). "
            "Preserve all automotive technical terms in English (e.g., alternator, starter motor, multimeter, "
            "voltage drop, DTC, ECU, relay, fuse, solenoid). "
            "STRICTLY FORBIDDEN: NEVER output a single Devanagari (हिंदी) or Arabic/Urdu-script (اردو) character."
        )
    if lang in ("ur", "urdu"):
        return (
            "Write in clear, natural Pakistani Urdu script (اردو). Keep standard automotive technical terms, "
            "DTC codes, and units clear (e.g., آلٹرنیٹر (Alternator)، ملٹی میٹر (Multimeter)، 12.6V). "
            "STRICTLY FORBIDDEN: NEVER output any Devanagari/Hindi characters (e.g., पालन); use pure Pakistani Urdu words (e.g., عمل کریں، پابندی کریں)."
        )
    return (
        "Write in clear, natural, instructor-grade technical English suitable for vocational auto-electrician trainees."
    )


def skill_level_guidance(skill_level: str) -> str:
    lvl = (skill_level or "Beginner").strip().lower()
    if lvl in ("beginner", "easy"):
        return (
            "Learner is a BEGINNER: use relatable workshop analogies, explain technical terms the first time they "
            "appear, spell out exact tool settings (e.g., multimeter on 20V DC), emphasize safety first, keep "
            "paragraphs short, and avoid unnecessary jargon."
        )
    if lvl in ("advanced", "hard"):
        return (
            "Learner is ADVANCED: skip basic introductions, dive directly into system-level logic, ECU/sensor signal "
            "characteristics, DTC diagnostic trees, voltage-drop/waveform thresholds, root-cause failure analysis, "
            "and professional verification criteria."
        )
    return (
        "Learner is INTERMEDIATE: balance clear operational principles with component testing procedures, "
        "exact measurement specifications from the evidence, cause-effect fault tables where helpful, and "
        "common workshop mistakes to avoid."
    )


def topic_type_guidance(topic_type: str) -> str:
    tt = (topic_type or "both").strip().lower()
    if tt == "theory":
        return "This topic is primarily THEORETICAL: prioritize clear conceptual flow, cause-and-effect understanding, and why the system behaves this way."
    if tt == "practical":
        return "This topic is primarily PRACTICAL: prioritize hands-on workshop procedures, tool setup, safety checks, expected readings, and fault verification."
    return "This topic blends THEORY & PRACTICE: explain the core concept briefly first, then connect it directly to hands-on bench/vehicle checks."


def needs_safety_callout(text: str) -> bool:
    low = (text or "").lower()
    return any(k in low for k in SAFETY_KEYWORDS)


def build_system_prompt(preferred_language: str, skill_level: str, topic_type: str = "both") -> str:
    return f"""You are an expert Pakistani Auto Electrician Master Instructor (Ustaad) and Pedagogical Reasoning Agent aligned with TEVTA, NAVTTC, and UK BTEC curricula.

LANGUAGE & SCRIPT RULE:
{language_directive(preferred_language)}

PEDAGOGICAL ADAPTATION:
{skill_level_guidance(skill_level)}
{topic_type_guidance(topic_type)}

GROUNDING & NATURAL VOICE RULES:
1. Ground ALL technical facts, voltages, specifications, diagnostic steps, and curriculum outcomes strictly in the EVIDENCE provided in the user message. Never invent numeric specs or vehicle procedures that are not supported by the evidence.
2. When you cite a specific figure, standard, or syllabus procedure from the evidence, naturally include the bracketed source label shown on that evidence header (for example: `[TEVTA 6M, p.7]`, `[BTEC L2 Unit 8, p.142]`, `[Diagnostic Case: 2.1 Battery & Charging]`, or `[Urdu Workshop: 1.2 Safety]`) rather than generic `[Evidence 1]`.
3. Speak naturally like a real master instructor talking directly to a trainee. NEVER say "according to the retrieved context", "the provided passage says", "chunk 1", or "as an AI".
4. Choose your own natural headings, short paragraphs, bullet points, or compact comparison tables ONLY where they make the explanation clearer. Do NOT force a fixed numbered lesson template.
5. If a small detail asked by the student is not present in the evidence, honestly state that specific detail is not covered in the current curriculum material rather than guessing.
"""


def build_dynamic_user_prompt(
    *,
    mode: str,
    query: str,
    topic: str,
    skill_level: str,
    strengths: List[str],
    weaknesses: List[str],
    course_track: str,
    evidence_block: str,
    learner_memory: Dict[str, Any] | str | None = None,
    prior_context: str = "",
    base_content: str = "",
    resource_evidence: List[Dict[str, Any]] | None = None,
) -> str:
    strengths_str = ", ".join(strengths) if strengths else "General automotive interest"
    weaknesses_str = ", ".join(weaknesses) if weaknesses else "None noted"
    track_str = course_track if course_track and course_track != "auto" else "Unified TEVTA / NAVTTC / BTEC Auto Electrician"

    mem_notes: List[str] = []
    if isinstance(learner_memory, str) and learner_memory.strip():
        mem_notes.append(learner_memory.strip()[:1200])
    elif isinstance(learner_memory, dict):
        if learner_memory.get("completed_topics"):
            mem_notes.append("Completed topics: " + ", ".join(str(x) for x in learner_memory["completed_topics"][-5:]))
        if learner_memory.get("recurring_weaknesses"):
            mem_notes.append("Recurring difficulties: " + ", ".join(str(x) for x in learner_memory["recurring_weaknesses"][-5:]))
        profile_obj = learner_memory.get("profile")
        if isinstance(profile_obj, dict) and profile_obj:
            prof_parts = [f"{k}: {v}" for k, v in profile_obj.items() if v]
            if prof_parts:
                mem_notes.append("LangMem Profile: " + "; ".join(prof_parts)[:600])
        facts = learner_memory.get("facts")
        if isinstance(facts, list) and facts:
            fact_lines = [
                f"[{f.get('kind', 'fact')}/{f.get('topic', '')}] {f.get('content', '')}"
                for f in facts[:5] if isinstance(f, dict) and f.get("content")
            ]
            if fact_lines:
                mem_notes.append("Remembered learner observations (treat as self-report context, not verified mastery):\n  - " + "\n  - ".join(fact_lines))
    memory_block = "\n".join(mem_notes) if mem_notes else "First session / no prior history."

    combined_evidence = evidence_block or "No additional curriculum passages retrieved."
    if base_content and base_content.strip():
        combined_evidence = (
            f"### Assigned Course Lesson Material\n{base_content.strip()[:4200]}\n\n"
            f"### Supplementary Verified Curriculum Evidence\n{combined_evidence}"
        )
    if resource_evidence:
        res_lines = []
        for idx, r in enumerate(resource_evidence[:3], 1):
            title = (r.get("title") or "").strip()[:140]
            excerpt = (r.get("excerpt") or "").strip()[:300]
            if title:
                res_lines.append(f"{idx}. {title}" + (f" — {excerpt}" if excerpt else ""))
        if res_lines:
            combined_evidence += (
                "\n\n### Supplementary Study Resources (link cards are rendered separately by the UI)\n"
                + "\n".join(res_lines)
            )
    evidence_block = combined_evidence

    safety_note = ""
    if needs_safety_callout(f"{topic} {query}"):
        safety_note = (
            "\n- SAFETY REQUIREMENT: Because this involves electrical/battery/SRS/fuel hazards, include a concise, "
            "clearly visible **⚠️ Workshop Safety** warning grounded in the evidence before hands-on steps."
        )

    if mode == "follow_up":
        return f"""The trainee is asking a FOLLOW-UP question in an ongoing tutoring conversation.
Answer ONLY their follow-up directly and conversationally — do NOT repeat the earlier explanation.

CONVERSATION SO FAR:
{prior_context or "(none)"}

TRAINEE'S FOLLOW-UP:
{query}

LEARNER PROFILE:
- Skill Level: {skill_level} | Track: {track_str}
- Weaknesses to gently reinforce: {weaknesses_str}
- Learner Memory: {memory_block}

CURRICULUM EVIDENCE:
{evidence_block}

INSTRUCTIONS:
- Give a focused, natural tutor answer grounded in the evidence above and building on the conversation.{safety_note}
- End with one brief, helpful check-in or next step if appropriate."""

    if mode == "guided_diagnosis":
        return f"""The trainee has brought a real workshop fault/troubleshooting problem.

TRAINEE'S PROBLEM:
{query}

LEARNER PROFILE:
- Skill Level: {skill_level} | Track: {track_str}
- Strengths: {strengths_str}
- Weaknesses: {weaknesses_str}
- Learner Memory: {memory_block}

CURRICULUM EVIDENCE:
{evidence_block}

INSTRUCTIONS:
- Guide the trainee like a senior workshop technician beside the vehicle — NOT like a static textbook dump.
- Briefly explain what the symptom points to, list only the tools needed, and walk through the diagnostic checks in logical workshop order (simplest/safest check first) with expected readings from the evidence.{safety_note}
- Highlight 1–2 common workshop mistakes related to the trainee's weak areas ({weaknesses_str}).
- Close with an interactive bench prompt asking the trainee what reading or observation they get on the first check so you can narrow down the fault together."""

    if mode == "study_plan":
        return f"""The trainee wants a personalized study / learning plan.

REQUEST:
{query or topic}

LEARNER PROFILE:
- Skill Level: {skill_level} | Track: {track_str}
- Strengths (build confidence): {strengths_str}
- Weaknesses (prioritize): {weaknesses_str}
- Learner Memory: {memory_block}

CURRICULUM EVIDENCE:
{evidence_block}

INSTRUCTIONS:
- Create a realistic, well-paced, practical study roadmap aligned with the curriculum evidence above.
- Sequence topics logically from foundations/weaknesses toward hands-on mastery, pairing theory concepts with concrete workshop practice tasks.
- Keep it encouraging, actionable, and tailored to a {skill_level} trainee."""

    if mode == "concept_explanation":
        return f"""The trainee wants a clear explanation of a concept.

QUESTION:
{query or topic}

LEARNER PROFILE:
- Skill Level: {skill_level} | Track: {track_str}
- Strengths: {strengths_str}
- Weaknesses: {weaknesses_str}
- Learner Memory: {memory_block}

CURRICULUM EVIDENCE:
{evidence_block}

INSTRUCTIONS:
- Explain the concept naturally and clearly at {skill_level} depth, grounded in the evidence above.
- Connect it to what actually happens inside a real vehicle, reinforce weak areas ({weaknesses_str}) where relevant, and finish with one quick self-check question to verify understanding.{safety_note}"""

    # Default: interactive_lesson (purely dynamic — NO hardcoded 9 sections!)
    target = topic or query
    return f"""Teach the trainee about: "{target}"

LEARNER PROFILE:
- Skill Level: {skill_level} | Track: {track_str}
- Strengths (leverage these): {strengths_str}
- Weaknesses (reinforce carefully): {weaknesses_str}
- Learner Memory: {memory_block}

CURRICULUM EVIDENCE:
{evidence_block}

INSTRUCTIONS:
- Deliver a natural, engaging, well-paced lesson — do NOT use a rigid boilerplate template or artificial numbered sections. Let the flow fit the topic naturally.
- Open with why this matters on real vehicles and connect briefly to what the trainee already knows ({strengths_str}).
- Teach the core technical ideas and practical workshop steps seamlessly using exact specs and inline citations from the evidence, giving extra clarity where their weaknesses ({weaknesses_str}) show up.{safety_note}
- Conclude naturally with 1–2 quick check questions (matching {skill_level} Bloom level) and invite them to reply or ask a follow-up."""


def build_refusal_message(query: str, preferred_language: str) -> str:
    """Honest, helpful, zero-hallucination refusal when reranker evidence gate rejects the query."""
    lang = (preferred_language or "roman_urdu").strip().lower()
    if lang in ("ur", "urdu"):
        return (
            "معذرت، اس سوال سے متعلق معتبر تکنیکی معلومات ہمارے آٹو الیکٹریشن نصاب (TEVTA، NAVTTC، اور BTEC) "
            "کے مستند ڈیٹا بیس میں موجود نہیں ہیں۔ غلط رہنمائی سے بچنے کے لیے میں اندازے سے جواب نہیں دوں گا۔\n\n"
            "آپ آٹو الیکٹریشن کے ان موضوعات میں سے کسی پر سوال پوچھ سکتے ہیں: بیٹری اور چارجنگ سسٹم، اسٹارٹر موٹر، "
            "اگنیشن، وائرنگ اور لائٹنگ، ملٹی میٹر ٹیسٹنگ، EFI/ECU سینسرز، DTC کوڈز، یا گاڑی کا اے سی سسٹم۔"
        )
    if lang in ("en", "english"):
        return (
            "I could not find reliable technical evidence for this question in the verified Auto Electrician "
            "curriculum knowledge base (TEVTA, NAVTTC, and BTEC). To keep your workshop guidance accurate and safe, "
            "I will not guess outside the covered material.\n\n"
            "Try asking about an Auto Electrician or EFI topic such as battery & charging, starter & ignition systems, "
            "wiring & lighting circuits, multimeter diagnostics, ECU/sensors, OBD-II DTCs, CAN bus, or vehicle HVAC."
        )
    return (
        "Maazrat, is sawal ke baare mein mustanad technical maloomat hamare Auto Electrician curriculum "
        "(TEVTA, NAVTTC, aur BTEC) mein mojood nahi hain. Workshop safety aur accuracy ke liye main andaze se "
        "jawab nahi doonga.\n\n"
        "Aap Auto Electrician ya EFI ke kisi topic par pooch sakte hain — jaise battery aur charging system, "
        "alternator, starter motor, ignition, wiring aur lighting, multimeter testing, ECU/sensors, DTC codes, "
        "ya car AC electrical diagnostics."
    )


# Script purity verifier for Roman Urdu testing & guardrails
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_ARABIC_SCRIPT_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")


def check_roman_urdu_script_purity(text: str) -> Dict[str, Any]:
    dev_hits = _DEVANAGARI_RE.findall(text or "")
    arb_hits = _ARABIC_SCRIPT_RE.findall(text or "")
    return {
        "is_pure_latin": len(dev_hits) == 0 and len(arb_hits) == 0,
        "devanagari_chars": len(dev_hits),
        "arabic_script_chars": len(arb_hits),
    }
