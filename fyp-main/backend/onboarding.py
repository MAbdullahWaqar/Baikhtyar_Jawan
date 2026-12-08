"""Persist the learner's onboarding draft and its LangMem extraction job."""

from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pymongo import ReturnDocument

from language_layer import Language, normalize_inputs
from learner_session import learner_key
from tutor_memory import configured as memory_configured, tutor_memory

WORD_LIMIT = 400
DEFAULT_ONBOARDING_LANGUAGE: Language = "urdu"
TEACHING_STYLES = {
    "step_by_step": "Use short, step-by-step explanations.",
    "worked_examples": "Teach using worked examples.",
    "diagrams": "Use diagrams and visual explanations where helpful.",
    "videos": "Prefer short demonstration videos where relevant resources are available.",
    "hands_on": "Use hands-on practice and practical workshop examples.",
    "no_preference": "",
}
DIFFICULTY = {
    "beginner": ("easy", 40),
    "intermediate": ("intermediate", 55),
    "advanced": ("advanced", 75),
    "unsure": ("easy", 40),
}


class OnboardingDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preferredLanguage: Language = DEFAULT_ONBOARDING_LANGUAGE
    teachingStyle: Literal["", "step_by_step", "worked_examples", "diagrams", "videos", "hands_on", "no_preference"] = ""
    startingPoint: Literal["", "beginner", "intermediate", "advanced", "unsure"] = ""
    experience: str = Field(default="", max_length=6000)
    learningDetails: str = Field(default="", max_length=6000)
    step: Literal[1, 2, 3] = 1

    @field_validator("experience", "learningDetails")
    @classmethod
    def limit_words(cls, value: str) -> str:
        if len(value.split()) > WORD_LIMIT:
            raise ValueError(f"Keep each answer within {WORD_LIMIT} words.")
        return value.strip()

    @property
    def complete(self) -> bool:
        return bool(self.teachingStyle and self.startingPoint and self.learningDetails)


class LearnerOnboarding:
    def __init__(self, users):
        self.users = users

    def _save_pending(self, user: dict, fields: dict) -> dict:
        updated = self.users.find_one_and_update(
            {"_id": user["_id"], "onboardingRequired": True, "onboardingSubmission": {"$exists": False}},
            {"$set": fields},
            return_document=ReturnDocument.AFTER,
        )
        return updated or self.users.find_one({"_id": user["_id"]})

    def save_draft(self, user: dict, draft: OnboardingDraft) -> dict:
        return self._save_pending(user, {"onboardingDraft": draft.model_dump()})

    def submit(self, user: dict, draft: OnboardingDraft) -> dict:
        if not memory_configured():
            raise RuntimeError("Learner memory is unavailable.")
        # Prepare the English transcript before accepting the submission so a translation error leaves an editable draft.
        written = [draft.experience, draft.learningDetails]
        messages = [{
            "role": "user", "english_text": entry.english_text,
            "source_language": entry.source_language, "original_text": original,
        } for original, entry in zip(written, normalize_inputs(written)) if entry]
        messages[0]["preferred_language_update"] = draft.preferredLanguage
        return self._save_pending(user, {
            "onboardingDraft": draft.model_dump(),
            "onboardingSubmission": {"id": uuid4().hex, "messages": messages},
        })

    def status(self, user: dict, *, retry: bool = False) -> dict:
        if not user.get("onboardingRequired"):
            return {"status": "complete"}
        draft = user.get("onboardingDraft") or OnboardingDraft(
            preferredLanguage=user.get("preferredLanguage") or DEFAULT_ONBOARDING_LANGUAGE,
        ).model_dump()
        submission = user.get("onboardingSubmission")
        if submission is None:
            return {"status": "draft", "draft": draft}
        if not memory_configured():
            raise RuntimeError("Learner memory is unavailable.")

        memory = tutor_memory()
        learner = learner_key(user)
        attempt = submission["id"]
        job = memory.interaction(learner, attempt)
        if job is None:
            # Recreate the same job if the app exited after saving the canonical submission.
            receipt = memory.record_onboarding(
                learner, attempt, submission["messages"], draft["preferredLanguage"],
                TEACHING_STYLES[draft["teachingStyle"]], draft["startingPoint"],
            )
            status = receipt.status
        else:
            status = job["status"]
        if status == "failed" and retry:
            memory.retry(learner, attempt)
            status = "pending"
        if status != "done":
            return {"status": "failed" if status == "failed" else "processing", "draft": draft}

        level, score = DIFFICULTY[draft["startingPoint"]]
        now = datetime.now(timezone.utc)
        self.users.update_one(
            {"_id": user["_id"], "onboardingRequired": True, "onboardingSubmission.id": attempt},
            {
                "$set": {
                    "onboardingRequired": False, "onboardingCompletedAt": now,
                    "preferredLanguage": draft["preferredLanguage"], "preferredLanguageUpdatedAt": now,
                    "level": level, "personalizationScore": score,
                },
                "$unset": {"onboardingDraft": "", "onboardingSubmission": ""},
            },
        )
        return {"status": "complete"}
