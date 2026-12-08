import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import ValidationError
from baikhtyar_memory.schemas import EMPTY_PROFILE, LearnerProfile
from baikhtyar_memory.service import MemoryService, namespaces

import onboarding
from language_layer import NormalizedText


@pytest.mark.parametrize("field", ["experience", "learningDetails"])
def test_each_written_answer_has_a_400_word_limit(field):
    onboarding.OnboardingDraft(**{field: "test " * 400})
    with pytest.raises(ValidationError, match="within 400 words"):
        onboarding.OnboardingDraft(**{field: "test " * 401})


def test_minimum_onboarding_requires_presets_and_a_written_answer():
    draft = onboarding.OnboardingDraft(teachingStyle="no_preference", startingPoint="unsure")
    assert not draft.complete
    draft.learningDetails = "I am still exploring."
    assert draft.complete


def test_onboarding_submits_normalized_text_and_finalizes_only_after_extraction(monkeypatch):
    users = Mock()
    memory = Mock()
    flow = onboarding.LearnerOnboarding(users)
    monkeypatch.setattr(onboarding, "memory_configured", lambda: True)
    monkeypatch.setattr(onboarding, "tutor_memory", lambda: memory)
    translated = NormalizedText(english_text="I want to learn fault diagnosis.", source_language="roman_urdu")
    normalize = Mock(return_value=[None, translated])
    monkeypatch.setattr(onboarding, "normalize_inputs", normalize)

    user = {"_id": "fixture", "onboardingRequired": True}
    draft = onboarding.OnboardingDraft(
        preferredLanguage="roman_urdu", teachingStyle="diagrams", startingPoint="intermediate",
        learningDetails="Mujhe fault diagnosis seekhni hai.", step=3,
    )
    users.find_one_and_update.side_effect = lambda key, update, **kwargs: {**user, **update["$set"]}
    pending = flow.submit(user, draft)
    normalize.assert_called_once_with(["", draft.learningDetails])
    messages = pending["onboardingSubmission"]["messages"]
    assert messages == [{
        "role": "user", "english_text": translated.english_text,
        "original_text": draft.learningDetails, "source_language": "roman_urdu",
        "preferred_language_update": "roman_urdu",
    }]

    memory.interaction.return_value = None
    memory.record_onboarding.return_value = SimpleNamespace(status="pending")
    assert flow.status(pending)["status"] == "processing"
    memory.record_onboarding.assert_called_once_with(
        "account_fixture", pending["onboardingSubmission"]["id"], messages,
        "roman_urdu", onboarding.TEACHING_STYLES["diagrams"], "intermediate",
    )
    users.update_one.assert_not_called()

    memory.interaction.return_value = {"status": "failed"}
    assert flow.status(pending)["status"] == "failed"
    assert flow.status(pending, retry=True)["status"] == "processing"
    memory.retry.assert_called_once()
    users.update_one.assert_not_called()

    memory.interaction.return_value = {"status": "done"}
    assert flow.status(pending)["status"] == "complete"
    query, update = users.update_one.call_args.args
    assert query["onboardingSubmission.id"] == pending["onboardingSubmission"]["id"]
    assert not update["$set"]["onboardingRequired"]
    assert update["$set"]["level"] == "intermediate"
    assert update["$set"]["preferredLanguage"] == "roman_urdu"
    assert set(update["$unset"]) == {"onboardingDraft", "onboardingSubmission"}


def test_seeded_profile_uses_the_indexed_langmem_default():
    store = SimpleNamespace(asearch=AsyncMock(return_value=[]), aput=AsyncMock())

    @asynccontextmanager
    async def open_store(_connection):
        yield store

    service = MemoryService(SimpleNamespace(embedding_dimensions=384), None, None, None)
    service._store = open_store
    profile = LearnerProfile(**{**EMPTY_PROFILE, "preferred_language": "urdu"})
    asyncio.run(service._seed_profile(None, "account_fixture", profile, None))

    store.aput.assert_awaited_once_with(
        namespaces("account_fixture")[0], "default", {"kind": "LearnerProfile", "content": profile.model_dump()},
    )
