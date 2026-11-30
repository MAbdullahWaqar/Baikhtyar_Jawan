"""Quiz judging, lesson personalization and Sparky through shared llama.cpp.

Task prompts are unchanged; inference is local with no hosted fallback.
"""

import json
import re

from llm_prompts import (
    BUILDER_VALIDATOR_SYSTEM,
    QUIZ_JUDGE_SYSTEM,
    build_personalization_system_prompt,
    build_personalization_user_prompt,
    build_quiz_judge_user_prompt,
    build_sparky_prompt,
)
from local_inference import generate


def _parse_judge_json(raw: str, expected_len: int) -> list[dict]:
    match = re.search(r"\[.*\]", raw.strip(), re.DOTALL)
    if match:
        try:
            arr = json.loads(match.group())
            if (
                isinstance(arr, list)
                and len(arr) == expected_len
                and all(isinstance(item, dict) for item in arr)
            ):
                out = []
                for i in range(expected_len):
                    item = arr[i] if i < len(arr) and isinstance(arr[i], dict) else {}
                    try:
                        marks = max(0, min(10, int(item.get("marks", 0))))
                    except (ValueError, TypeError):
                        marks = 0
                    out.append(
                        {
                            "marks": marks,
                            "suggestion": str(
                                item.get("suggestion", "No feedback available.")
                            ),
                        }
                    )
                return out
        except (json.JSONDecodeError, TypeError):
            pass
    # Do not turn a broken completion into legitimate zero scores.
    raise ValueError("Invalid quiz judge JSON")


def judge_quiz(items: list[dict]) -> tuple[list[dict], str | None]:
    if not items:
        return [], None
    user_prompt = build_quiz_judge_user_prompt(items)
    raw = generate(user_prompt, QUIZ_JUDGE_SYSTEM + "\nWrite all feedback in English.", temperature=0.1, max_tokens=2048)
    try:
        parsed = _parse_judge_json(raw, len(items))
    except ValueError:
        parsed = builder_fix_judge_format(raw, len(items))
    level_context = None
    try:
        level_prompt = (
            "Based on the student answers and marks below, state in one short sentence "
            "in English where the learner is lacking (e.g. 'Struggles with Apply-level procedures')."
        )
        level_context = (
            generate(
                f"Questions graded:\n{user_prompt}\n\nGrades: {json.dumps(parsed)}\n\n{level_prompt}",
                temperature=0.2,
                max_tokens=150,
            ).strip()[:200]
            or None
        )
    except Exception:
        pass  # Optional summary; judging succeeded.
    return parsed, level_context


def builder_fix_judge_format(raw_judge_output: str, expected_len: int) -> list[dict]:
    user_msg = f"Input (fix if needed; output must have exactly {expected_len} elements):\n{raw_judge_output[:8000]}"
    return _parse_judge_json(
        generate(user_msg, BUILDER_VALIDATOR_SYSTEM, temperature=0.1, max_tokens=2048),
        expected_len,
    )


def personalize_content(
    topic_name: str,
    base_content: str,
    quiz_qas: list[dict],
    user_level: str,
    previous_quiz_feedback: str | None = None,
    last_topic_recap: str | None = None,
    output_language: str = "en",
) -> str:
    system = build_personalization_system_prompt(
        user_level, output_language=output_language
    )
    prompt = build_personalization_user_prompt(
        topic_name=topic_name,
        base_content=base_content,
        quiz_qas=quiz_qas,
        user_level=user_level,
        previous_quiz_feedback=previous_quiz_feedback,
        last_topic_recap=last_topic_recap,
        output_language=output_language,
    )
    return generate(prompt, system, temperature=0.4, max_tokens=4096)


def sparky_reply(
    conversation_history: str, retrieved_chunks: str, user_question: str
) -> str:
    return generate(
        build_sparky_prompt(conversation_history, retrieved_chunks, user_question),
        temperature=0.55,
        max_tokens=4096,
    )
