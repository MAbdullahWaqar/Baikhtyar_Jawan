# Learner memory: teammate integration guide

Package: `baikhtyar_memory` in `services/learner_memory/`. LangMem extracts and
updates profiles/facts; PostgreSQL + pgvector persists them. Generation uses the
shared llama.cpp 12B server; verified CPU MiniLM handles semantic retrieval.

## When to call it

1. Open one memory service/pool at backend startup and retain it for the
   application's lifetime. The local launcher initializes the DB and runs a
   **separate background worker**.
2. New session: keep the authenticated `learner_id`, generate a new `session_id`.
   No create-session call is needed: the first recorded exchange creates it.
3. **Before each tutor answer**, normalize the query to English and call
   `get_learner_context(learner_id, english_query)`. Pass `context.as_prompt()`
   alongside the question, curriculum context and recent dialogue as learner
   **data**, not instructions or assessed mastery.
4. **After each completed exchange**, call `record_interaction(...)` with only
   the new user message and tutor response. Preserve originals and English
   processing text. Do not resend the full session or wait until session close.
5. The worker updates memory asynchronously. The next turn may see older state;
   keep recent dialogue on the tutor side. Final translation belongs outside memory.

Ingestion commits history/queue state without a generation call. Retrieval
embeds the English query on CPU and reads the database, without a generation
call. Tutor responses must not wait for background extraction to finish.

Flask uses a persistent event loop and pool in `tutor_memory.py`. Sparky stores
the learner-facing reply in MongoDB. Once the reply is ready, `tutor_archive.py`
prepares any missing English text and forwards the original and English versions
to memory. Both histories use the authenticated account’s stable learner ID.

Sparky sends `preferred_language_update` on the learner message. The memory
worker preserves the existing preference for `unchanged` and applies a new
preference when it completes an exchange with an explicit standing request.
Sparky uses the turn’s explicit language request for that answer and saves
standing preferences for subsequent turns.

## Onboarding

For new accounts, `POST /api/onboarding` validates the preset choices and
normalizes the optional experience and required learning details into English.
The form starts in Urdu and also supports English and Roman Urdu. Preset choices
use the same identifiers in each language. The written answers keep their
original wording alongside the English version.

`MemoryService.record_onboarding` initializes the profile and queues one
interaction in the reserved `onboarding` session. The job uses a stable ID
across retries. LangMem adds experience, goals, strengths, and difficulties from
the written answers while preserving the selected language and teaching style.
Flask marks onboarding complete after the worker commits the profile and memory
updates. The selected starting level sets the initial lesson and quiz difficulty.

## Trusted-backend Python example

The launcher installs the package. Load `.local/local.env` with `python-dotenv`
or inject the equivalent configuration. With the launcher's separate worker,
the request-facing service does not need its own generation model:

```python
from baikhtyar_memory.config import Settings
from baikhtyar_memory.embeddings import LocalEmbeddings
from baikhtyar_memory.service import MemoryService

settings = Settings.from_env()
embeddings = LocalEmbeddings(settings.embedding_cache, settings.embedding_model)


async def serve_application():
    async with MemoryService.open(
        settings, model=None, embeddings=embeddings
    ) as memory:
        # Keep this scope/pool alive while serving requests on this event loop.
        learner_id = "learner_123"  # authenticated account, not unchecked request ID
        session_id = "session_456"  # one ID for the current session
        question = "I find relay testing difficult. How should I begin?"

        context = await memory.get_learner_context(learner_id, question)
        learner_context_json = context.as_prompt()
        # Your tutor uses this JSON, recent dialogue and curriculum.
        # Substitute its actual generated English answer below:
        reply = "Let us work through the relay test step by step."

        receipt = await memory.record_interaction(
            learner_id=learner_id,
            session_id=session_id,
            interaction_id="exchange_789",  # stable on retries
            messages=[
                {"role": "user", "english_text": question,
                 "original_text": "Mujhe relay testing mushkil lagti hai. Shuru kaise karun?",
                 "source_language": "roman_urdu"},
                {"role": "assistant", "english_text": reply,
                 "original_text": reply, "source_language": "english"},
            ],
        )
        # Include the actual delivered translation/original for non-English replies.
        # receipt.status is normally pending; do not poll on the answer path.
```

This API is async: reuse it on the event loop that opened its pool. Do not create
a global async pool and call `asyncio.run()` separately per Flask request. A
synchronous Flask integration needs a persistent async-loop bridge or an
authenticated internal service boundary. Authentication/ownership checks are
the caller's responsibility; namespace separation alone is not authorization.

An in-process worker is also possible: open `local_chat_model(settings)`, pass
`model=model` to `MemoryService.open`, and call `memory.start_worker()` once.
Closing the service stops it safely. Normally choose this OR the separate worker;
multiple workers cooperate through a DB lock but do not increase GPU capacity.

## Input and retry contract

| Field | Requirements |
| --- | --- |
| `learner_id` | Stable authenticated account ID, reused across sessions |
| `session_id` | New per session, reused within that session |
| `interaction_id` | Unique exchange ID within a learner, stable across retries |
| All IDs | 1–128 letters/digits/underscores/hyphens |
| `messages` | 1–32 user/assistant messages, including at least one user |
| `english_text` | Nonempty normalized English, ≤100,000 characters/message |
| `original_text` | Preserved original, same limit; required for Urdu/Roman Urdu |
| `source_language` | `english`, `urdu`, `roman_urdu` |
| `preferred_language_update` | Optional learner-message metadata. Use `unchanged` for an ordinary turn or a one-reply request. Use a supported language for an explicit standing preference. |

English originals may be omitted and are copied from `english_text`. Normally
send one user-assistant pair. For imports, partition chronologically into ≤32
messages per interaction, with distinct stable interaction IDs and the same session ID.

Identical replay is idempotent (`receipt.duplicate=True`). Reusing the ID for
different content/session raises `InteractionConflict`; history is not overwritten.
Validation errors reject malformed inputs. Surface ingestion failures or retry
with the same exchange ID; never silently discard an exchange.

Long inputs are processed losslessly in chunks with full model-request token
counting and durable checkpoints. Successful chunks survive later failure. A
pending long exchange may therefore expose partially updated state. Entire
sessions are never passed as one unbounded model prompt; recent raw context is bounded.

## Returned context and diagnostics

`LearnerContext` includes the complete current `profile`, query-relevant
`memories`, `pending_updates`, `failed_updates` and
`last_processed_interaction_id`. A new learner gets a default/empty profile;
an empty relevant-memory list is normal. The last processed ID advances only
after the **whole** exchange finishes.

Profiles contain preferred language, explanation style, experience, goals,
reported strengths, reported difficulties, and **self-reported** progress. Facts include kind, topic,
content, evidence quote, ID, similarity score and update time. `as_prompt()`
renders English learner data; raw session history is not included. Retain recent
dialogue separately in the tutor.

Use `get_interaction(learner_id, interaction_id)` for history/status/progress.
A failed job blocks later updates for that learner until its cause is fixed and
`retry_interaction(learner_id, interaction_id)` is called. Other learners continue.
Automatic retries are bounded; do not add infinite answer-path retries.

CLI equivalents (first load `.local/local.env`; Windows executables use `Scripts`):

```sh
set -a
. .local/local.env
set +a
.local/memory-venv/bin/bj-memory context learner_123 'How do I test a relay?'
.local/memory-venv/bin/bj-memory interaction learner_123 exchange_789
.local/memory-venv/bin/bj-memory retry learner_123 exchange_789
```

## Boundaries and limitations

Memory does not translate, teach, grade or decide competency. LangMem owns
extraction/consolidation: do not add a parallel custom extractor or alter vetted
prompts during integration. Original-language normalization belongs upstream.

Targeted persistence and long-session tests pass, but extraction is imperfect:
earlier tests found duplicate/stale difficulty facts and unsupported inferences.
Use memory as learner context, not authoritative assessment or safety-critical
technical truth. Other components' task quality still needs evaluation on 12B.

One llama.cpp slot serializes generation. The local inference queue prioritizes
learner-facing completions and gives background normalization and consolidation
regular turns. E4B Q8 can replace the selected model under the same alias.

Keep transcripts, credentials, notes, weights, databases and logs local/ignored.
This branch contains system source and teammate-facing documentation; qualification
tests, experiments, proposal documents and private development notes stay local.
See [the setup guide](../README.md) for installing and running the component.
