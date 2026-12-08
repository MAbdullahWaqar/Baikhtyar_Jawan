"""Learner schemas shared by the application and the qualification experiment."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,128}$")]


class LearnerProfile(BaseModel):
    """Concise current profile of an automotive-electrician learner."""

    model_config = ConfigDict(extra="forbid")
    preferred_language: Literal["unknown", "english", "urdu", "roman_urdu"] = Field(
        description="Ongoing reply language preference; unknown if unstated. Preserve it for one-reply requests."
    )
    explanation_style: str = Field(description="Explicit explanation preference; empty string if unstated.")
    experience: str = Field(description="Explicit learner training/job background; empty string if unstated.")
    learning_goals: list[str] = Field(description="All current explicit personal learning goals; [] if none.")
    reported_difficulties: list[str] = Field(
        description="All explicitly reported current technical difficulties; [] if none. Questions are not difficulties."
    )
    reported_strengths: list[str] = Field(
        default_factory=list, description="Technical skills the learner explicitly says they are confident using."
    )
    reported_progress: list[str] = Field(
        description="Explicit self-reported progress, NOT assessed mastery; [] if none. Remove obsolete claims on relapse."
    )


EMPTY_PROFILE = {
    "preferred_language": "unknown",
    "explanation_style": "",
    "experience": "",
    "learning_goals": [],
    "reported_difficulties": [],
    "reported_strengths": [],
    "reported_progress": [],
}


class LearnerMemory(BaseModel):
    """One durable personal fact with a verbatim learner quote as evidence."""

    model_config = ConfigDict(extra="forbid")
    kind: Literal["background", "goal", "difficulty", "strength", "self_reported_progress"]
    topic: str = Field(min_length=1, description="Concise English topic identifying this personal fact.")
    content: str = Field(
        min_length=1, description="Standalone English learner fact, preserving units and negation."
    )
    evidence_quote: str = Field(
        min_length=1, description="Exact contiguous quote from a USER message supporting the current fact."
    )


class InteractionMessage(BaseModel):
    """Input from the upstream tutor/translation pipeline, not a model tool schema."""

    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant"]
    english_text: str = Field(min_length=1, max_length=100_000)
    original_text: str | None = Field(default=None, min_length=1, max_length=100_000)
    source_language: Literal["english", "urdu", "roman_urdu"] = "english"
    preferred_language_update: Literal["unchanged", "english", "urdu", "roman_urdu"] | None = None

    @model_validator(mode="after")
    def validate_original(self):
        if self.preferred_language_update is not None and self.role != "user":
            raise ValueError("Only a learner message can carry a profile language update")
        if not self.english_text.strip():
            raise ValueError("english_text must not be blank")
        if self.original_text is None:
            if self.source_language != "english":
                raise ValueError("Original Urdu/Roman Urdu text must accompany its English normalization")
            self.original_text = self.english_text
        if not self.original_text.strip():
            raise ValueError("original_text must not be blank")
        return self


class Interaction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    learner_id: Identifier
    session_id: Identifier
    interaction_id: Identifier
    messages: list[InteractionMessage] = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def require_learner_message(self):
        if not any(message.role == "user" for message in self.messages):
            raise ValueError("An interaction must contain a learner message")
        return self


class InteractionReceipt(BaseModel):
    interaction_id: str
    sequence: int
    status: Literal["pending", "done", "failed"]
    duplicate: bool


class MemoryRecord(BaseModel):
    memory_id: str
    memory: LearnerMemory
    score: float | None
    updated_at: datetime


class LearnerContext(BaseModel):
    learner_id: str
    profile: LearnerProfile
    memories: list[MemoryRecord]
    pending_updates: int
    failed_updates: int
    last_processed_interaction_id: str | None

    def as_prompt(self) -> str:
        """English context data for the tutor; no answer generation or translation."""
        data = {
            "learner_profile": self.profile.model_dump(),
            "relevant_memories": [record.memory.model_dump() for record in self.memories],
            "pending_memory_updates": self.pending_updates,
        }
        import json

        return json.dumps(data, ensure_ascii=False)


class ProcessingResult(BaseModel):
    learner_id: str
    interaction_id: str
    status: Literal["done", "pending", "failed"]
    attempts: int
    error_code: str | None = None
    chunks_processed: int = 0
