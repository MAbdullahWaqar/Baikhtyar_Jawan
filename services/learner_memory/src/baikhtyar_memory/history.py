"""Lossless input segmentation and bounded recent context, not memory extraction."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Cursor:
    message: int = 0
    offset: int = 0


@dataclass(frozen=True)
class InputBatch:
    context: list[dict[str, str]]
    current: list[dict[str, str]]
    next_cursor: Cursor
    complete: bool

    @property
    def messages(self):
        return self.context + self.current


def boundary(text: str, limit: int) -> int:
    """Prefer paragraphs/sentences/whitespace; hard-split only if necessary.

    Return a character offset including delimiters, so concatenating primary chunks
    recovers the exact source text, even Unicode and unbroken technical strings.
    """
    if len(text) <= limit:
        return len(text)
    window = text[:limit]
    for pattern in (r"\n\s*\n", r"(?<=[.!?])\s+", r"\s+"):
        points = [match.end() for match in re.finditer(pattern, window) if match.end() >= limit // 2]
        if points:
            return points[-1]
    return limit


def next_batch(messages: list[dict], cursor: Cursor, previous_rows: list[dict], budget: int) -> InputBatch:
    """Visit every current character once in order; old context may be bounded.

    Cursor indexes the immutable English messages, not the original language. Changes
    to the size budget on retry/restart therefore cannot skip or replay primary text.
    """
    if budget < 1:
        raise ValueError("Input budget must be positive")
    if cursor.message < 0 or cursor.message >= len(messages):
        raise ValueError("Invalid input checkpoint")
    if not 0 <= cursor.offset < len(messages[cursor.message]["english_text"]):
        raise ValueError("Invalid character checkpoint")
    remaining = sum(len(m["english_text"]) for m in messages[cursor.message :]) - cursor.offset
    # Keep room for context on long inputs. Ordinary exchanges that fit stay whole.
    primary_budget = budget if remaining <= budget else budget - min(2000, budget // 4)
    current, used = [], 0
    index, offset = cursor.message, cursor.offset
    while index < len(messages) and used < primary_budget:
        message = messages[index]
        text = message["english_text"]
        end = offset + boundary(text[offset : offset + primary_budget - used + 1], primary_budget - used)
        current.append({"role": message["role"], "content": text[offset:end]})
        used += end - offset
        if end == len(text):
            index, offset = index + 1, 0
        else:
            offset = end
            break

    room = budget - used
    context_reversed = []
    # Recently consumed text from this same oversized exchange supplies local continuity.
    consumed = [(m["role"], m["english_text"]) for m in messages[: cursor.message]]
    if cursor.offset:
        consumed.append(
            (messages[cursor.message]["role"], messages[cursor.message]["english_text"][: cursor.offset])
        )
    for role, text in reversed(consumed):
        if not room:
            break
        tail = text[-room:]
        context_reversed.append({"role": role, "content": tail})
        room -= len(tail)
    context = list(reversed(context_reversed))
    older = []
    for row in previous_rows:  # newest first; keep older exchanges complete
        exchange = [{"role": m["role"], "content": m["english_text"]} for m in row["messages"]]
        size = sum(len(m["content"]) for m in exchange)
        if size > room:
            break
        older.append(exchange)
        room -= size
    context = [m for exchange in reversed(older) for m in exchange] + context
    return InputBatch(context, current, Cursor(index, offset), index == len(messages))
