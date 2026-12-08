"""Use one async learner-memory pool from the synchronous local application."""

import asyncio
import atexit
import os
from concurrent.futures import TimeoutError
from threading import Event, Lock, Thread

from baikhtyar_memory.config import Settings
from baikhtyar_memory.embeddings import LocalEmbeddings
from baikhtyar_memory.service import MemoryService


def configured():
    return bool(os.getenv("BJ_MEMORY_DATABASE_URL") and os.getenv("BJ_MEMORY_EMBEDDING_CACHE"))


class TutorMemory:
    def __init__(self):
        self._manager = None
        self._service = None
        self._loop = asyncio.new_event_loop()
        self._lock = asyncio.Lock()
        self._thread = Thread(target=self._run, name="tutor-memory-loop", daemon=True)
        self._ready = Event()
        self._thread.start()
        self._ready.wait()
        atexit.register(self.close)

    def _run(self):
        asyncio.set_event_loop(self._loop)
        self._ready.set()
        self._loop.run_forever()
        pending = asyncio.all_tasks(self._loop)
        for task in pending:
            task.cancel()
        if pending:
            self._loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
        self._loop.close()

    async def _call(self, method, *args):
        async with self._lock:
            if self._service is None:
                settings = Settings.from_env()
                embeddings = LocalEmbeddings(settings.embedding_cache, settings.embedding_model)
                manager = MemoryService.open(settings, model=None, embeddings=embeddings)
                self._service = await manager.__aenter__()
                self._manager = manager
        return await getattr(self._service, method)(*args)

    def _submit(self, method, *args, timeout):
        future = asyncio.run_coroutine_threadsafe(self._call(method, *args), self._loop)
        try:
            return future.result(timeout=timeout)
        except TimeoutError:
            future.cancel()
            raise

    def context(self, learner_id, english_query):
        return self._submit("get_learner_context", learner_id, english_query, timeout=5)

    def profile(self, learner_id):
        return self._submit("get_learner_profile", learner_id, timeout=5)

    def record(self, learner_id, session_id, interaction_id, messages):
        return self._submit("record_interaction", learner_id, session_id, interaction_id, messages, timeout=12)

    def record_onboarding(self, learner_id, interaction_id, messages, language, teaching_style, starting_point):
        return self._submit(
            "record_onboarding", learner_id, interaction_id, messages,
            language, teaching_style, starting_point, timeout=15,
        )

    def interaction(self, learner_id, interaction_id):
        return self._submit("get_interaction", learner_id, interaction_id, timeout=5)

    def retry(self, learner_id, interaction_id):
        return self._submit("retry_interaction", learner_id, interaction_id, timeout=5)

    def close(self):
        if not self._loop.is_running():
            return
        try:
            if self._manager is not None:
                future = asyncio.run_coroutine_threadsafe(self._manager.__aexit__(None, None, None), self._loop)
                try:
                    future.result(timeout=3)
                except TimeoutError:
                    future.cancel()
        finally:
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join(timeout=3)


_bridge_lock = Lock()
_bridge = None


def tutor_memory():
    global _bridge
    with _bridge_lock:
        if _bridge is None:
            _bridge = TutorMemory()
        return _bridge
