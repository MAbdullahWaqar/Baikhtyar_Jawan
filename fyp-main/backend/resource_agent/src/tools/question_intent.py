"""Send "what is X" questions to the catalogue entry that introduces X.

Word overlap and embeddings cannot tell "what is an alternator" from "adjust
the alternator belt", because both name the same part. The introductory entry
for each common part is listed in config/basics_entries.json.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from .resource_ranking import QueryConcepts, tokens

BASICS_PATH = Path(__file__).resolve().parents[2] / "config" / "basics_entries.json"

_DEFINITION = re.compile(
    r"\b(?:what\s+(?:is|are)|what's|define|definition|meaning|"
    r"(?:kya|kia)\s+(?:hota|hoti|hote|hai|he|hain)|matlab)\b|کیا\s*(?:ہے|ہوتا|ہوتی|ہوتے|ہیں)",
    re.IGNORECASE,
)
_PROCEDURE_QUESTION = re.compile(
    r"\b(?:how\s+(?:to|do|can|should)|test\w*|check\w*|adjust\w*|repair\w*|replac\w*|install\w*|remov\w*|"
    r"fix\w*|overhaul\w*|troubleshoot\w*|diagnos\w*|fault\w*|problem|procedure|steps|kaise|kese|kharab)\b|کیسے",
    re.IGNORECASE,
)


def is_definition_question(query: str) -> bool:
    """True for "what is X", unless the learner also asks how to do something with X."""
    return bool(_DEFINITION.search(query or "")) and not _PROCEDURE_QUESTION.search(query or "")


@lru_cache(maxsize=1)
def _basics_entries() -> tuple[tuple[frozenset[str], str], ...]:
    """(words, concept id), most specific first so "starter motor" wins over "starter"."""
    data = json.loads(BASICS_PATH.read_text(encoding="utf-8"))
    return tuple(sorted(((frozenset(tokens(term)), cid) for term, cid in data.items()),
                        key=lambda entry: -len(entry[0])))


def basics_concept_id(query: str, concepts: QueryConcepts) -> str | None:
    """The introductory entry a definition question asks for, or None for any other question."""
    if not is_definition_question(query):
        return None
    words = set(tokens(query)).union(*(tokens(alias) for alias in concepts.matched_aliases))
    return next((cid for term, cid in _basics_entries() if term <= words), None)
