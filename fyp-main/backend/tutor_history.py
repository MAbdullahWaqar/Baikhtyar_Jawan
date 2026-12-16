"""Durable Sparky exchanges, with read access to earlier daily chat history."""

import re

from pymongo import DESCENDING

from language_layer import LanguageLayerError, has_arabic_letters, normalize_inputs


_MAX_MESSAGES = 42
# Internal retrieval labels such as "[Evidence 1]" or "[Evidence 1, 5]" that the model copies into replies.
_EVIDENCE_LABEL = re.compile(
    r"[ \t]*\[\s*Evidence\s*\d+(?:\s*(?:,|and|&)\s*(?:Evidence\s*)?\d+)*\s*\]", re.IGNORECASE,
)


def without_evidence_labels(reply):
    """The reply as the learner should see it; None stays None."""
    return None if reply is None else _EVIDENCE_LABEL.sub("", reply)


def turn_messages(turn):
    at = turn["createdAt"].isoformat().removesuffix("+00:00") + "Z"
    ready = turn.get("reply") is not None
    return [
        {"role": "user", "content": turn["question"], "at": at, "sourceLanguage": turn.get("sourceLanguage")},
        {"role": "assistant", "content": without_evidence_labels(turn.get("reply")) or "", "at": at, "turnId": turn["turnId"],
         "replyLanguage": turn.get("replyLanguage"), "translationPending": not ready,
         "resources": turn.get("resources", []) if ready else [], "contextStatus": turn.get("contextStatus", {})},
    ]


def _recent_turns(turns, learner_id, date_key, limit):
    return list(turns.find({"learnerId": learner_id, "dateKey": date_key}).sort(
        [("createdAt", DESCENDING), ("_id", DESCENDING)]
    ).limit(limit))


def day_messages(turns, sessions, learner_id, legacy_id, date_key):
    recent = _recent_turns(turns, learner_id, date_key, _MAX_MESSAGES // 2)
    messages = [message for turn in reversed(recent) for message in turn_messages(turn)]
    if len(messages) < _MAX_MESSAGES and legacy_id:
        previous = sessions.find_one({"userId": legacy_id, "dateKey": date_key}, {"messages": 1})
        display_history = [
            {key: value for key, value in message.items() if key != "englishText"}
            for message in ((previous or {}).get("messages") or []) if isinstance(message, dict)
        ]
        messages = (display_history + messages)[-_MAX_MESSAGES:]
    return messages


def english_day_context(turns, sessions, learner_id, legacy_id, date_key):
    """Read canonical recent dialogue and normalize older display-only messages on access."""
    recent = _recent_turns(turns, learner_id, date_key, 6)
    entries = []
    if len(recent) < 6 and legacy_id:
        old = sessions.find_one({"userId": legacy_id, "dateKey": date_key}, {"messages": 1})
        messages = (old or {}).get("messages") or []
        for index, message in enumerate(messages):
            if isinstance(message, dict) and message.get("role") in {"user", "assistant"}:
                entries.append((message["role"], message.get("content"), message.get("englishText"), sessions,
                                old["_id"], f"messages.{index}.englishText"))
    for turn in reversed(recent):
        entries.append(("user", turn["question"], turn.get("englishQuery"), turns, turn["_id"], "englishQuery"))
        if turn.get("reply"):
            english = turn.get("englishReply")
            if not english and turn.get("replyLanguage") == "english" and not has_arabic_letters(turn["reply"]):
                english = turn["reply"]
            entries.append(("assistant", turn["reply"], english, turns, turn["_id"], "englishReply"))

    selected = []
    room = 2400
    for role, original, english, collection, key, field in reversed(entries[-12:]):
        text = english or original
        if not isinstance(text, str) or not text.strip():
            continue
        length = min(len(text), room)
        selected.append((role, text[-length:], english, collection, key, field, length == len(text)))
        room -= length
        if not room:
            break
    selected.reverse()
    pending = [text for _, text, english, *_ in selected if not english]
    try:
        translated = iter(normalize_inputs(pending)) if pending else iter(())
    except LanguageLayerError:
        # Known English context remains usable while an older message is awaiting normalization.
        translated = iter([None] * len(pending))
    lines = []
    for role, text, english, collection, key, field, complete in selected:
        if not english:
            result = next(translated)
            if result is None:
                continue
            text = result.english_text
            if complete:
                update = {field: text}
                if field == "englishQuery":
                    update["sourceLanguage"] = result.source_language
                collection.update_one({"_id": key, field: None}, {"$set": update})
        lines.append(f"{role}: {text}")
    return "\n".join(lines)[-2400:]


def session_summaries(turns, sessions, learner_id, legacy_id):
    summaries = {}
    if legacy_id:
        for session in sessions.find({"userId": legacy_id}).sort("dateKey", DESCENDING).limit(60):
            date = session.get("dateKey")
            if not date:
                continue
            messages = session.get("messages") or []
            last_question = next((str(m.get("content", "")) for m in reversed(messages)
                                  if isinstance(m, dict) and m.get("role") == "user"), "")
            summaries[date] = {"dateKey": date, "preview": last_question[:120],
                                             "messageCount": len(messages), "updatedAt": session.get("updatedAt")}

    for day in turns.aggregate([
        {"$match": {"learnerId": learner_id}},
        {"$sort": {"dateKey": -1, "createdAt": -1, "_id": -1}},
        {"$group": {"_id": "$dateKey", "preview": {"$first": "$question"},
                    "count": {"$sum": 2}, "updatedAt": {"$first": "$createdAt"}}},
        {"$sort": {"_id": -1}},
        {"$limit": 60},
    ]):
        date = day["_id"]
        previous_count = summaries.get(date, {}).get("messageCount", 0)
        summaries[date] = {"dateKey": date, "preview": day["preview"][:120],
                           "messageCount": previous_count + day["count"], "updatedAt": day["updatedAt"]}

    result = [summaries[date] for date in sorted(summaries, reverse=True)[:60]]
    for row in result:
        if row["updatedAt"]:
            row["updatedAt"] = row["updatedAt"].isoformat()
    return result
