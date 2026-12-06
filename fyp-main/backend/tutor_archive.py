"""Forward completed chat exchanges to LangMem with durable retry state."""

from datetime import datetime, timedelta, timezone
from threading import Event, Lock, Thread
from pymongo import ReturnDocument

from baikhtyar_memory.config import inference_timeout
from baikhtyar_memory.errors import InteractionConflict
from language_layer import has_arabic_letters, normalize_input
from tutor_memory import configured, tutor_memory


def memory_message(role, original, language=None, english=None, *, renew_claim=None):
    if not english:
        if language == "english" and not has_arabic_letters(original):
            english = original
        else:
            normalized = normalize_input(original, background=True, before_request=renew_claim)
            english = normalized.english_text
            language = normalized.source_language
    return {"role": role, "original_text": original, "english_text": english,
            "source_language": language or "english"}


class TutorArchive:
    def __init__(self, turns):
        self._turns = turns
        self._started = False
        self._start_lock = Lock()
        self._wake = Event()

    def notify(self):
        if not configured():
            return
        with self._start_lock:
            if not self._started:
                Thread(target=self._run, name="tutor-archive", daemon=True).start()
                self._started = True
        self._wake.set()

    def _run(self):
        while True:
            self._wake.clear()
            try:
                if self.process_one():
                    continue
            except Exception as exc:
                print(f"[Tutor] Memory forwarding unavailable ({type(exc).__name__})")
            self._wake.wait(2)

    def process_one(self):
        # Forward the oldest unarchived exchange for each learner before their later exchanges.
        now = datetime.now(timezone.utc)
        pending = next(self._turns.aggregate([
            {"$match": {"memory.status": "pending"}},
            {"$sort": {"createdAt": 1, "_id": 1}},
            {"$group": {"_id": "$learnerId", "turn": {"$first": "$$ROOT"}}},
            {"$replaceRoot": {"newRoot": "$turn"}},
            {"$match": {"memory.nextAttemptAt": {"$lte": now}}},
            {"$sort": {"createdAt": 1, "_id": 1}},
            {"$limit": 1},
        ]), None)
        if not pending:
            return False

        lease = timedelta(seconds=inference_timeout(background=True) + 30)
        claimed = self._turns.find_one_and_update(
            {"_id": pending["_id"], "memory.status": "pending", "memory.nextAttemptAt": {"$lte": now}},
            {"$set": {"memory.nextAttemptAt": now + lease}, "$inc": {"memory.attempts": 1}},
            return_document=ReturnDocument.AFTER,
        )
        if not claimed:
            return False
        claim = {"_id": claimed["_id"], "memory.attempts": claimed["memory"]["attempts"]}

        def renew():
            result = self._turns.update_one(claim, {"$set": {"memory.nextAttemptAt": datetime.now(timezone.utc) + lease}})
            if not result.matched_count:
                raise RuntimeError("Memory forwarding claim expired")

        try:
            # Save the normalized payload before recording it so retries use the same exchange hash.
            messages = claimed["memory"].get("messages")
            if messages is None:
                messages = [
                    memory_message("user", claimed["question"], claimed.get("sourceLanguage"),
                                   claimed.get("englishQuery"), renew_claim=renew),
                    memory_message("assistant", claimed["reply"], claimed.get("replyLanguage"),
                                   claimed.get("englishReply"), renew_claim=renew),
                ]
                if preference := claimed.get("languagePreferenceUpdate"):
                    messages[0]["preferred_language_update"] = preference
                if not self._turns.update_one(claim, {"$set": {
                    "memory.messages": messages, "englishQuery": messages[0]["english_text"],
                    "englishReply": messages[1]["english_text"], "sourceLanguage": messages[0]["source_language"],
                }}).matched_count:
                    return True
            tutor_memory().record(claimed["learnerId"], f"sparky_{claimed['dateKey']}", claimed["turnId"], messages)
        except InteractionConflict:
            self._turns.update_one(claim, {"$set": {"memory.status": "failed", "memory.error": "InteractionConflict"}})
        except Exception as exc:
            delay = min(300, 5 * 2 ** min(claimed["memory"]["attempts"] - 1, 6))
            self._turns.update_one(claim, {"$set": {
                "memory.nextAttemptAt": datetime.now(timezone.utc) + timedelta(seconds=delay),
                "memory.error": type(exc).__name__,
            }})
        else:
            self._turns.update_one(claim, {"$set": {"memory.status": "forwarded"},
                                          "$unset": {"memory.messages": "", "memory.error": "", "memory.nextAttemptAt": ""}})
        return True
