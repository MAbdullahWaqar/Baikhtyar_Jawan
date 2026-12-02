"""Canonical curriculum taxonomy & metadata normalizer.

Maps any text, topic, or syllabus heading onto the 4-pillar Auto Electrician & EFI
curriculum ontology derived from `Hierarchy Chat.jpeg`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, Any, List, Tuple

_TAXONOMY_PATH = Path(__file__).resolve().parent / "curriculum_taxonomy.json"
_CACHE: Dict[str, Any] | None = None


def load_taxonomy() -> Dict[str, Any]:
    global _CACHE
    if _CACHE is None:
        with _TAXONOMY_PATH.open("r", encoding="utf-8") as f:
            _CACHE = json.load(f)
    return _CACHE


def _build_flat_subtopics() -> List[Dict[str, Any]]:
    tax = load_taxonomy()
    flat = []
    for pillar in tax["pillars"]:
        for sub in pillar["subtopics"]:
            flat.append({
                "pillar_id": pillar["id"],
                "pillar_name": f"{pillar['id']}. {pillar['name']}",
                "subtopic_id": sub["id"],
                "subtopic_name": f"{sub['id']} {sub['name']}",
                "topic_type": sub["topic_type"],
                "keywords": [k.lower() for k in sub.get("keywords", [])],
            })
    return flat


_FLAT_SUBTOPICS: List[Dict[str, Any]] | None = None


def get_flat_subtopics() -> List[Dict[str, Any]]:
    global _FLAT_SUBTOPICS
    if _FLAT_SUBTOPICS is None:
        _FLAT_SUBTOPICS = _build_flat_subtopics()
    return _FLAT_SUBTOPICS


def map_to_taxonomy(topic: str = "", text: str = "") -> Dict[str, str]:
    """Return best matching pillar, subtopic, and topic_type."""
    topic_l = (topic or "").lower()
    text_l = (text or "")[:1500].lower()

    best_score = 0.0
    best_match: Dict[str, Any] | None = None

    for sub in get_flat_subtopics():
        score = 0.0
        for kw in sub["keywords"]:
            if not kw:
                continue
            # Use word boundary for short ASCII keywords to avoid substring false positives (e.g., 'ac' in 'practice')
            if kw.isascii() and len(kw) <= 4:
                pat = rf"\b{re.escape(kw)}\b"
                if re.search(pat, topic_l):
                    score += 3.5
                if re.search(pat, text_l):
                    score += 1.2
            else:
                if kw in topic_l:
                    score += 3.0
                if kw in text_l:
                    score += 1.0
        if score > best_score:
            best_score = score
            best_match = sub

    # Infer explicit theory/practical override if present in heading
    topic_type_override = None
    if "(theory + practical)" in topic_l or "theory and practical" in topic_l:
        topic_type_override = "both"
    elif "(practical)" in topic_l or "practical task" in topic_l or "workshop" in topic_l:
        topic_type_override = "practical"
    elif "(theory)" in topic_l:
        topic_type_override = "theory"

    if best_match and best_score >= 1.0:
        return {
            "taxonomy_pillar": best_match["pillar_name"],
            "taxonomy_subtopic_id": best_match["subtopic_id"],
            "taxonomy_subtopic": best_match["subtopic_name"],
            "topic_type": topic_type_override or best_match["topic_type"],
        }

    return {
        "taxonomy_pillar": "1. Foundational Knowledge",
        "taxonomy_subtopic_id": "1.1",
        "taxonomy_subtopic": "1.1 Basic Electrical Theory",
        "topic_type": topic_type_override or "both",
    }


def normalize_language(raw: str | None, text: str = "") -> str:
    """Normalize language strictly to 'en' or 'ur' (detecting Urdu script from text when needed)."""
    if text:
        sample = text[:2000]
        alpha = sum(1 for c in sample if c.isalpha())
        arabic = sum(
            1 for c in sample
            if (0x0600 <= ord(c) <= 0x06FF) or (0x0750 <= ord(c) <= 0x077F) or (0xFB50 <= ord(c) <= 0xFDFF)
        )
        if alpha >= 15 and (arabic / max(alpha, 1)) >= 0.25:
            return "ur"
        if alpha >= 15 and (arabic / max(alpha, 1)) < 0.05:
            return "en"

    val = (raw or "en").strip().lower()
    if val in ("ur", "urdu"):
        return "ur"
    if val in ("roman_urdu", "roman", "roman urdu"):
        return "roman_urdu"
    return "en"


def normalize_skill_level(raw: str | None) -> str:
    val = (raw or "All").strip().lower()
    if val in ("easy", "beginner", "basic", "l1", "level 1"):
        return "Beginner"
    if val in ("intermediate", "medium", "l2", "level 2"):
        return "Intermediate"
    if val in ("hard", "advanced", "expert", "l3", "level 3"):
        return "Advanced"
    return "All"
