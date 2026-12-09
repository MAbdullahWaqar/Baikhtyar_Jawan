"""Sign-in protection: attempt limits and equal-time password checks."""

import time
from datetime import datetime, timedelta, timezone

import bcrypt
from pymongo.collection import Collection

UTC = timezone.utc

# A real bcrypt hash of a throwaway value. Checking against it when an email is unknown makes
# "no such account" take as long as "wrong password", so response time reveals nothing.
_DUMMY_HASH = bcrypt.hashpw(b"not-a-real-password", bcrypt.gensalt())


def verify_password(password: str, hashed) -> bool:
    try:
        stored = hashed if isinstance(hashed, (bytes, bytearray)) else str(hashed).encode("utf-8")
        return bcrypt.checkpw(password.encode("utf-8"), stored)
    except (ValueError, TypeError):
        return False


def verify_or_burn_time(password: str, user: dict | None) -> bool:
    """Check the password, spending the same time even when there is no such account."""
    if user is None:
        bcrypt.checkpw(password.encode("utf-8")[:72], _DUMMY_HASH)
        return False
    return verify_password(password, user.get("passwordHash", b""))


class AttemptLimiter:
    """Counts events per key inside a sliding window, stored in MongoDB so restarts do not reset it."""

    def __init__(self, collection: Collection, *, window_seconds: int):
        self.collection = collection
        self.window = timedelta(seconds=window_seconds)
        try:
            collection.create_index("at", expireAfterSeconds=window_seconds, name="ttl_attempt")
            collection.create_index([("key", 1), ("at", -1)], name="by_key")
        except Exception as error:  # MongoDB offline at start-up: limits switch on once it is back
            print(f"[AuthSecurity] Attempt index not created ({type(error).__name__}).")

    def retry_after(self, key: str, limit: int) -> int:
        """Seconds until another attempt is allowed, or 0 when under the limit."""
        since = datetime.now(UTC) - self.window
        recent = list(self.collection.find({"key": key, "at": {"$gte": since}}, {"at": 1}).sort("at", 1))
        if len(recent) < limit:
            return 0
        # The limit lifts when enough of the oldest events age out of the window.
        lifts_at = recent[len(recent) - limit]["at"].replace(tzinfo=UTC) + self.window
        return max(1, int((lifts_at - datetime.now(UTC)).total_seconds()) + 1)

    def record(self, key: str) -> None:
        self.collection.insert_one({"key": key, "at": datetime.now(UTC)})

    def clear(self, key: str) -> None:
        self.collection.delete_many({"key": key})
