"""Application history/queue/context integration. LangMem owns memory extraction and writes."""

import asyncio
import hashlib
import json
import logging
from collections.abc import Sequence
from contextlib import asynccontextmanager, suppress
from importlib.resources import files
from uuid import NAMESPACE_DNS, uuid5

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langgraph.store.postgres import AsyncPostgresStore
from langmem import create_memory_store_manager
from langsmith import tracing_context
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool
from pydantic import TypeAdapter

from .config import Settings
from .errors import ContextBudgetExceeded, InteractionConflict, MemoryDataError, StoreConfigurationMismatch
from .history import Cursor, next_batch
from .llm import LlamaCppChat, capacity_control
from .prompts import MEMORY_INSTRUCTIONS, PROFILE_INSTRUCTIONS
from .schemas import (
    EMPTY_PROFILE,
    Identifier,
    Interaction,
    InteractionMessage,
    InteractionReceipt,
    LearnerContext,
    LearnerMemory,
    LearnerProfile,
    MemoryRecord,
    ProcessingResult,
)

logger = logging.getLogger(__name__)
_ID = TypeAdapter(Identifier)
ONBOARDING_SESSION_ID = "onboarding"
DEFAULT_PROFILE_KEY = "default"
# One memory job per database at a time: the target device shares a single local SLM.
_WORKER_LOCK = 724914907135


def namespaces(learner_id: str):
    learner_id = _ID.validate_python(learner_id)
    return ("baikhtyar", learner_id, "profile"), ("baikhtyar", learner_id, "memories")


def payload_hash(interaction: Interaction, *, profile: LearnerProfile | None = None,
                 memory: LearnerMemory | None = None) -> str:
    payload = {
        "session_id": interaction.session_id,
        "messages": [_stored_message(message) for message in interaction.messages],
    }
    if profile is not None:
        payload["initial_profile"] = profile.model_dump()
    if memory is not None:
        payload["initial_memory"] = memory.model_dump()
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _stored_message(message: InteractionMessage) -> dict:
    # Keep the serialized contract and hashes of exchanges recorded before language metadata existed.
    exclude = {"preferred_language_update"} if message.preferred_language_update is None else set()
    return message.model_dump(exclude=exclude)


async def _profile_item(store, profile_ns):
    items = await store.asearch(profile_ns, limit=2, refresh_ttl=False)
    if len(items) > 1:
        raise MemoryDataError("More than one current learner profile")
    return items[0] if items else None


class MemoryService:
    """Trusted-backend Python API. Authentication/translation belong to the caller."""

    def __init__(
        self,
        settings: Settings,
        pool: AsyncConnectionPool,
        model: BaseChatModel | None,
        embeddings: Embeddings,
    ):
        self.settings, self.pool = settings, pool
        self.model, self.embeddings = model, embeddings
        self.index = {"dims": settings.embedding_dimensions, "embed": embeddings, "fields": ["content"]}
        self._stop = asyncio.Event()
        self._worker_task = None

    @asynccontextmanager
    async def _store(self, conn):
        """Finish the owned built-in store's batch task before releasing its connection.

        The locked LangGraph store cancels this task in __del__, not __aexit__.
        Explicit teardown prevents a cancelled chunk's queued write from outliving
        its savepoint and using a connection returned to the pool.
        """
        store = AsyncPostgresStore(conn, index=self.index)
        try:
            async with store:
                yield store
        finally:
            if store._task is not None:
                store._task.cancel()
                with suppress(asyncio.CancelledError):
                    await store._task

    @classmethod
    @asynccontextmanager
    async def open(
        cls,
        settings: Settings,
        *,
        model: BaseChatModel | None,
        embeddings: Embeddings,
        initialize: bool = False,
    ):
        async with AsyncConnectionPool(
            settings.database_url.get_secret_value(),
            min_size=1,
            max_size=4,
            kwargs={"autocommit": True, "row_factory": dict_row, "prepare_threshold": 0},
            open=False,
            timeout=10,
        ) as pool:
            await pool.wait(timeout=10)
            service = cls(settings, pool, model, embeddings)
            try:
                if initialize:
                    await service.initialize()
                await service.verify_configuration()
                yield service
            finally:
                await service.stop_worker()

    async def initialize(self):
        """Explicit migrations for a dedicated memory database, not per-request setup."""
        async with self.pool.connection() as conn:
            await conn.execute(
                files("baikhtyar_memory").joinpath("migrations.sql").read_text(), prepare=False
            )
            expected = (
                self.settings.embedding_model,
                self.settings.embedding_revision,
                self.settings.embedding_dimensions,
            )
            async with conn.transaction():
                await conn.execute(
                    "INSERT INTO bj_memory.configuration (embedding_model, embedding_revision, embedding_dimensions) "
                    "VALUES (%s, %s, %s) ON CONFLICT (singleton) DO NOTHING",
                    expected,
                )
                row = await (await conn.execute("SELECT * FROM bj_memory.configuration")).fetchone()
                if (
                    row["embedding_model"],
                    row["embedding_revision"],
                    row["embedding_dimensions"],
                ) != expected:
                    raise StoreConfigurationMismatch(
                        "Use the existing embedding configuration or a new database"
                    )
            async with self._store(conn) as store:
                await store.setup()

    async def verify_configuration(self):
        async with self.pool.connection() as conn:
            row = await (await conn.execute("SELECT * FROM bj_memory.configuration")).fetchone()
            if row is None or (
                row["embedding_model"],
                row["embedding_revision"],
                row["embedding_dimensions"],
            ) != (
                self.settings.embedding_model,
                self.settings.embedding_revision,
                self.settings.embedding_dimensions,
            ):
                raise StoreConfigurationMismatch("Use the existing embedding configuration or a new database")

    async def record_interaction(
        self,
        learner_id: str,
        session_id: str,
        interaction_id: str,
        messages: Sequence[InteractionMessage | dict],
    ):
        return await self._record_interaction(Interaction(
            learner_id=learner_id,
            session_id=session_id,
            interaction_id=interaction_id,
            messages=list(messages),
        ))

    async def record_onboarding(
        self, learner_id: str, interaction_id: str, messages: Sequence[InteractionMessage | dict],
        preferred_language: str, explanation_style: str, starting_point: str,
    ) -> InteractionReceipt:
        """Seed explicit form answers and queue English free-text extraction together."""
        profile = LearnerProfile.model_validate({
            **EMPTY_PROFILE, "preferred_language": preferred_language, "explanation_style": explanation_style,
        })
        memory = None
        if starting_point != "unsure":
            memory = LearnerMemory(
                kind="background", topic="Starting automotive electrical experience",
                content=f"At onboarding, the learner described their experience level as {starting_point}.",
                evidence_quote=starting_point,
            )
        return await self._record_interaction(Interaction(
            learner_id=learner_id, session_id=ONBOARDING_SESSION_ID,
            interaction_id=interaction_id, messages=list(messages),
        ), profile=profile, memory=memory)

    async def _record_interaction(self, interaction: Interaction, *, profile: LearnerProfile | None = None,
                                  memory: LearnerMemory | None = None) -> InteractionReceipt:
        learner_id, session_id, interaction_id = interaction.learner_id, interaction.session_id, interaction.interaction_id
        digest = payload_hash(interaction, profile=profile, memory=memory)
        async with self.pool.connection() as conn, conn.transaction():
            # Concurrent ingestion for this learner must commit in sequence order.
            await conn.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"baikhtyar-ingest:{learner_id}",)
            )
            await conn.execute(
                "INSERT INTO bj_memory.sessions (learner_id, session_id) VALUES (%s, %s) "
                "ON CONFLICT DO NOTHING",
                (learner_id, session_id),
            )
            row = await (
                await conn.execute(
                    "INSERT INTO bj_memory.interactions "
                    "(learner_id, session_id, interaction_id, messages, payload_hash) "
                    "VALUES (%s,%s,%s,%s,%s) ON CONFLICT (learner_id, interaction_id) DO NOTHING "
                    "RETURNING sequence, status, payload_hash",
                    (
                        learner_id,
                        session_id,
                        interaction_id,
                        Jsonb([_stored_message(message) for message in interaction.messages]),
                        digest,
                    ),
                )
            ).fetchone()
            duplicate = row is None
            if duplicate:
                row = await (
                    await conn.execute(
                        "SELECT sequence, status, payload_hash FROM bj_memory.interactions "
                        "WHERE learner_id=%s AND interaction_id=%s",
                        (learner_id, interaction_id),
                    )
                ).fetchone()
                if row["payload_hash"] != digest:
                    raise InteractionConflict("Interaction ID already belongs to different content/session")
            elif profile is not None:
                await self._seed_profile(conn, learner_id, profile, memory)
        return InteractionReceipt(
            interaction_id=interaction_id, sequence=row["sequence"], status=row["status"], duplicate=duplicate
        )

    async def _seed_profile(self, conn, learner_id: str, profile: LearnerProfile,
                            memory: LearnerMemory | None) -> None:
        profile_ns, memory_ns = namespaces(learner_id)
        async with self._store(conn) as store:
            if await _profile_item(store, profile_ns) is None:
                # LangMem searches for the current profile by vector before patching it.
                await store.aput(profile_ns, DEFAULT_PROFILE_KEY,
                                 {"kind": "LearnerProfile", "content": profile.model_dump()})
            if memory is not None:
                memory_key = uuid5(NAMESPACE_DNS, str((*memory_ns, "onboarding-level"))).hex
                await store.aput(memory_ns, memory_key, {"kind": "LearnerMemory", "content": memory.model_dump()})

    async def get_learner_context(self, learner_id: str, query: str) -> LearnerContext:
        profile_ns, memory_ns = namespaces(learner_id)
        if not query.strip():
            raise ValueError("query must contain English-normalized text")
        async with self.pool.connection() as conn, conn.transaction():
            # One consistent view while an atomic profile/collection update commits.
            await conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            async with self._store(conn) as store:
                current = await _profile_item(store, profile_ns)
                profile = LearnerProfile.model_validate(current.value["content"] if current else EMPTY_PROFILE)
                items = await store.asearch(
                    memory_ns, query=query, limit=self.settings.retrieval_limit, refresh_ttl=False
                )
            memories = [
                MemoryRecord(
                    memory_id=item.key,
                    memory=LearnerMemory.model_validate(item.value["content"]),
                    score=item.score,
                    updated_at=item.updated_at,
                )
                for item in items
                if item.score is not None and item.score >= self.settings.min_similarity
            ]
            counts = await (
                await conn.execute(
                    "SELECT COUNT(*) FILTER (WHERE status='pending') AS pending, "
                    "COUNT(*) FILTER (WHERE status='failed') AS failed "
                    "FROM bj_memory.interactions WHERE learner_id=%s",
                    (learner_id,),
                )
            ).fetchone()
            last = await (
                await conn.execute(
                    "SELECT interaction_id FROM bj_memory.interactions "
                    "WHERE learner_id=%s AND status='done' ORDER BY sequence DESC LIMIT 1",
                    (learner_id,),
                )
            ).fetchone()
        return LearnerContext(
            learner_id=learner_id,
            profile=profile,
            memories=memories,
            pending_updates=counts["pending"],
            failed_updates=counts["failed"],
            last_processed_interaction_id=last["interaction_id"] if last else None,
        )

    async def get_learner_profile(self, learner_id: str) -> LearnerProfile:
        profile_ns, _ = namespaces(learner_id)
        async with self.pool.connection() as conn, self._store(conn) as store:
            item = await _profile_item(store, profile_ns)
            return LearnerProfile.model_validate(item.value["content"] if item else EMPTY_PROFILE)

    async def get_interaction(self, learner_id: str, interaction_id: str):
        """Return preserved original/English history and processing state for one exchange."""
        _ID.validate_python(learner_id)
        _ID.validate_python(interaction_id)
        async with self.pool.connection() as conn:
            return await (
                await conn.execute(
                    "SELECT session_id, interaction_id, messages, status, attempts, error_code, "
                    "next_message_index, next_char_offset, chunks_processed, processing_char_budget, total_attempts, "
                    "created_at, processed_at FROM bj_memory.interactions "
                    "WHERE learner_id=%s AND interaction_id=%s",
                    (learner_id, interaction_id),
                )
            ).fetchone()

    async def process_one(self) -> ProcessingResult | None:
        """Process one resumable chunk; LangMem writes and its checkpoint commit together."""
        if self.model is None:
            raise RuntimeError("A chat model is required to process memory updates")
        async with self.pool.connection() as conn, conn.transaction():
            locked = await (
                await conn.execute(
                    "SELECT pg_try_advisory_xact_lock(%s) AS acquired",
                    (_WORKER_LOCK,),
                )
            ).fetchone()
            if not locked["acquired"]:
                return None
            job = await (
                await conn.execute(
                    "SELECT i.* FROM bj_memory.interactions i WHERE i.status='pending' "
                    "AND i.next_attempt_at<=now() AND NOT EXISTS ("
                    "SELECT 1 FROM bj_memory.interactions older WHERE older.learner_id=i.learner_id "
                    "AND older.sequence<i.sequence AND older.status IN ('pending','failed')) "
                    "ORDER BY i.next_attempt_at, i.sequence LIMIT 1 FOR UPDATE SKIP LOCKED",
                )
            ).fetchone()
            if job is None:
                return None
            attempts = job["attempts"] + 1
            await conn.execute(
                "UPDATE bj_memory.interactions SET attempts=%s, total_attempts=total_attempts+1 WHERE sequence=%s",
                (attempts, job["sequence"]),
            )
            try:
                rows = await (
                    await conn.execute(
                        "SELECT messages FROM bj_memory.interactions WHERE learner_id=%s AND session_id=%s "
                        "AND sequence<%s ORDER BY sequence DESC LIMIT %s",
                        (
                            job["learner_id"],
                            job["session_id"],
                            job["sequence"],
                            self.settings.history_interactions - 1,
                        ),
                    )
                ).fetchall()
                budget = min(
                    job["processing_char_budget"] or self.settings.history_char_budget,
                    self.settings.history_char_budget,
                )
                cursor = Cursor(job["next_message_index"], job["next_char_offset"])
                language_update = next((m["preferred_language_update"] for m in reversed(job["messages"])
                                        if m.get("preferred_language_update") is not None), None)
                while True:
                    batch = next_batch(job["messages"], cursor, rows, budget)
                    try:
                        # Guard failures roll back both managers before trying a smaller
                        # input. Previously committed chunks retain their checkpoints.
                        async with conn.transaction():
                            await self._update_profile_and_facts(
                                conn, job["learner_id"], batch.messages, language_update, batch.complete,
                                onboarding=job["session_id"] == ONBOARDING_SESSION_ID,
                            )
                            status = "done" if batch.complete else "pending"
                            await conn.execute(
                                "UPDATE bj_memory.interactions SET status=%s, error_code=NULL, "
                                "processed_at=CASE WHEN %s THEN clock_timestamp() ELSE NULL END, "
                                "next_message_index=%s, next_char_offset=%s, chunks_processed=chunks_processed+1, "
                                "processing_char_budget=%s, attempts=%s, next_attempt_at=clock_timestamp() "
                                "WHERE sequence=%s",
                                (
                                    status,
                                    batch.complete,
                                    batch.next_cursor.message,
                                    batch.next_cursor.offset,
                                    budget,
                                    attempts if batch.complete else 0,
                                    job["sequence"],
                                ),
                            )
                        break
                    except ContextBudgetExceeded:
                        if budget == 1:
                            raise
                        budget = max(1, budget // 2)
                return ProcessingResult(
                    learner_id=job["learner_id"],
                    interaction_id=job["interaction_id"],
                    status=status,
                    attempts=attempts,
                    chunks_processed=job["chunks_processed"] + 1,
                )
            except Exception as exc:
                permanent = isinstance(
                    exc, (ContextBudgetExceeded, FileNotFoundError, StoreConfigurationMismatch)
                )
                status = "failed" if permanent or attempts >= self.settings.max_attempts else "pending"
                await conn.execute(
                    "UPDATE bj_memory.interactions SET status=%s, error_code=%s, "
                    "next_attempt_at=now() + %s * interval '1 second' WHERE sequence=%s",
                    (
                        status,
                        type(exc).__name__,
                        self.settings.retry_seconds * 2 ** (attempts - 1),
                        job["sequence"],
                    ),
                )
                logger.warning(
                    "Memory update %s ended with %s (%s)", job["interaction_id"], status, type(exc).__name__
                )
                return ProcessingResult(
                    learner_id=job["learner_id"],
                    interaction_id=job["interaction_id"],
                    status=status,
                    attempts=attempts,
                    error_code=type(exc).__name__,
                    chunks_processed=job["chunks_processed"],
                )

    async def _update_profile_and_facts(self, conn, learner_id, messages, language_update, complete, *, onboarding):
        profile_ns, memory_ns = namespaces(learner_id)
        async with self._store(conn) as store:
            before = await _profile_item(store, profile_ns)
            previous = before.value["content"] if before else EMPTY_PROFILE
            if before and "reported_strengths" not in previous:
                previous = LearnerProfile.model_validate(previous).model_dump()
                await store.aput(profile_ns, before.key, {**before.value, "content": previous})

            await self._update_with_langmem(store, profile_ns, memory_ns, messages)
            preferences = {}
            if language_update is not None:
                language = previous["preferred_language"]
                if complete and language_update != "unchanged":
                    language = language_update
                preferences["preferred_language"] = language
            if onboarding:
                preferences["explanation_style"] = previous["explanation_style"]
            if not preferences:
                return

            after = await _profile_item(store, profile_ns)
            content = after.value["content"] if after else EMPTY_PROFILE
            if all(content[field] == value for field, value in preferences.items()):
                return
            value = dict(after.value) if after else {"kind": "LearnerProfile"}
            value["content"] = LearnerProfile.model_validate({**content, **preferences}).model_dump()
            await store.aput(profile_ns, after.key if after else DEFAULT_PROFILE_KEY, value)

    async def _update_with_langmem(self, store, profile_ns, memory_ns, messages):
        model = self.model
        if isinstance(model, LlamaCppChat) and model.context_guard is not None:
            model = model.model_copy(update={"context_guard": model.context_guard.for_memory()})
        profile_manager = create_memory_store_manager(
            model,
            schemas=[LearnerProfile],
            instructions=PROFILE_INSTRUCTIONS,
            enable_inserts=False,
            enable_deletes=False,
            namespace=profile_ns,
            store=store,
            default_factory=lambda _: LearnerProfile(**EMPTY_PROFILE),
            query_limit=4,
        )
        memory_manager = create_memory_store_manager(
            model,
            schemas=[LearnerMemory],
            instructions=MEMORY_INSTRUCTIONS,
            enable_inserts=True,
            enable_deletes=True,
            namespace=memory_ns,
            store=store,
            query_limit=self.settings.recall_limit,
        )
        with tracing_context(enabled=False), capacity_control():
            for manager in (profile_manager, memory_manager):
                await manager.ainvoke(
                    {"messages": messages, "max_steps": 1}, config={"recursion_limit": 20}
                )

    async def retry_interaction(self, learner_id: str, interaction_id: str) -> bool:
        _ID.validate_python(learner_id)
        _ID.validate_python(interaction_id)
        async with self.pool.connection() as conn:
            result = await conn.execute(
                "UPDATE bj_memory.interactions SET status='pending', attempts=0, next_attempt_at=now(), "
                "error_code=NULL WHERE learner_id=%s AND interaction_id=%s AND status='failed'",
                (learner_id, interaction_id),
            )
        return result.rowcount == 1

    async def run_worker(self, stop: asyncio.Event | None = None):
        if self.model is None:
            raise RuntimeError("A chat model is required to process memory updates")
        stop = stop if stop is not None else self._stop
        while not stop.is_set():
            try:
                result = await self.process_one()
            except Exception as exc:
                logger.warning("Memory worker database/connection error: %s", type(exc).__name__)
                result = None
            if result is None:
                try:
                    await asyncio.wait_for(stop.wait(), timeout=self.settings.poll_seconds)
                except TimeoutError:
                    pass

    def start_worker(self):
        if self.model is None:
            raise RuntimeError("A chat model is required to process memory updates")
        if self._worker_task is None or self._worker_task.done():
            self._stop.clear()
            self._worker_task = asyncio.create_task(self.run_worker(), name="learner-memory-worker")

    async def stop_worker(self):
        self._stop.set()
        if self._worker_task is not None:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
            self._worker_task = None
