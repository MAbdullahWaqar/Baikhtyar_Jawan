"""SQLite cache of successful web retrieval results.

Learners often ask the same question, so a cached answer avoids repeat API
calls (YouTube quota, Tavily credits) and repeat scraping (fewer blocks).
Only non-empty, successful web results are stored; failures are never cached.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from ..models.resource_search import SearchResult

SCHEMA = """CREATE TABLE IF NOT EXISTS web_results (
    key TEXT PRIMARY KEY,
    query TEXT NOT NULL,
    providers TEXT NOT NULL,
    results TEXT NOT NULL,
    created_at REAL NOT NULL
)"""


def normalize_query(query: str) -> str:
    """Case, spacing and punctuation differences should hit the same entry."""
    return " ".join(re.findall(r"\w+", (query or "").casefold()))


class WebResultCache:
    def __init__(self, path: Path | str, ttl_hours: float = 72.0, clock=time.time):
        self.path = Path(path)
        self.ttl_seconds = ttl_hours * 3600
        self.clock = clock
        self._lock = threading.Lock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute(SCHEMA)

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            yield db
            db.commit()
        finally:
            db.close()

    @staticmethod
    def key(query: str, language: str | None, resource_type: str) -> str:
        raw = json.dumps([normalize_query(query), language or "", resource_type])
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, query: str, language: str | None, resource_type: str
            ) -> tuple[list[SearchResult], list[str], float] | None:
        """Return (results, providers, age_seconds), or None on a miss or an expired entry."""
        key = self.key(query, language, resource_type)
        with self._lock, self._connect() as db:
            row = db.execute("SELECT providers, results, created_at FROM web_results WHERE key = ?",
                             (key,)).fetchone()
            if row is None:
                return None
            age = self.clock() - row[2]
            if age > self.ttl_seconds:
                db.execute("DELETE FROM web_results WHERE key = ?", (key,))
                return None
        try:
            results = [SearchResult.model_validate(item) for item in json.loads(row[1])]
        except (ValueError, TypeError):
            return None  # an unreadable entry is a miss, not an error
        return results, json.loads(row[0]), age

    def put(self, query: str, language: str | None, resource_type: str,
            results: list[SearchResult], providers: list[str]) -> None:
        if not results:
            return
        payload = json.dumps([r.model_dump(mode="json") for r in results], ensure_ascii=False)
        with self._lock, self._connect() as db:
            db.execute("INSERT OR REPLACE INTO web_results VALUES (?, ?, ?, ?, ?)",
                       (self.key(query, language, resource_type), normalize_query(query),
                        json.dumps(providers), payload, self.clock()))

    def purge_expired(self) -> int:
        with self._lock, self._connect() as db:
            cursor = db.execute("DELETE FROM web_results WHERE created_at < ?",
                                (self.clock() - self.ttl_seconds,))
            return cursor.rowcount
