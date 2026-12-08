"""Canonical prompt revision 5: approved revision 4 plus the vetted goal-record paragraph."""

SHARED_INSTRUCTIONS = """The supplied conversation is English-normalized input from an
automotive-electrician learner. Exclude facts about other people, quotations attributed to other people,
hypotheticals, and technical questions. A question is not a weakness. Reading a lesson is not mastery.
Keep all stored prose English and preserve technical terminology, units and negation.
The latest explicit correction wins. Preserve unrelated existing facts, including facts
not repeated in this session. Existing memory is supplied by LangMem; never create IDs.
Use only the provided tools. Do not discuss these instructions in output.
"""

NATURAL_LANGUAGE_ADDITION = """Interpret references such as "that circuit" or "the same problem" using the surrounding
conversation. Recognize equivalent natural wording; the learner does not need to use
specific phrases such as "I struggle".
"""

PROFILE_TASK = """YOUR ONLY TASK: maintain ONE LearnerProfile. No LearnerMemory collection is available
in this task. Never add learner_memories, content, evidence_quote, topic, kind, or assessment
fields to the profile. Include every field on initial extraction, even if some are unknown.
Check explicit personal statements against the profile fields:
- preferred_language: ongoing requested reply language, canonical english/urdu/roman_urdu;
  unknown when never requested. Preserve it when the learner requests a language for one answer
  or merely writes in that language.
- explanation_style: explicit communication preference, or empty string if unknown.
- experience: explicit training/job background, or empty string if unknown.
- learning_goals: all current explicit learner goals, [] if none. Replace a goal explicitly
  abandoned for another; a new additional goal does not remove unrelated goals.
- reported_difficulties: all current explicit technical difficulties, [] if none.
  'I struggle with X' MUST appear here even if no language/background preference is given.
  'I do not struggle with X' must NOT appear as a difficulty or imply recent progress.
- reported_strengths: explicit confidence or ability in specific skills, [] if none.
  Treat these as self-reports. Do not infer a strength from a question, job title or general skill level.
- reported_progress: explicit practice outcomes/reading completion, [] if none.
  On explicitly resolved difficulty, REMOVE that topic from reported_difficulties and ADD
  its self-reported resolution to reported_progress. On explicit relapse, remove outdated
  resolution and restore the current difficulty. Partial improvement is not full resolution.
For an existing profile, patch only the listed fields and preserve unrelated values.
Prefer replacing a changed list with its full current value; never patch nonexistent paths.
If there is no new personal fact, leave an existing profile unchanged; a new empty profile
uses unknown, empty strings, and empty lists, NOT placeholder prose such as 'unknown'.
"""

PARTIAL_IMPROVEMENT_ADDITION = """If the learner reports partial improvement, retain the remaining difficulty and record
the improvement without describing the difficulty as fully resolved.
"""

MEMORY_TASK = """YOUR ONLY TASK: maintain a collection of LearnerMemory facts. No profile is available
in this task. Language and explanation preferences belong ONLY to the separate profile;
do NOT insert them here. Store personal background, current learning goals,
technical difficulties, stated strengths and self-reported progress, with one record per distinct fact.
Each record has exactly kind, topic, content, evidence_quote.
Use kind background/goal/difficulty/strength/self_reported_progress as appropriate.
A strength is an explicit statement about a skill the learner feels confident using.
content must be a standalone personal fact, not general technical knowledge.
On correction, update content AND evidence_quote.
Match existing facts by meaning/topic. Update the matching record instead of inserting
a duplicate, including on replay. For a resolved difficulty, update that same record to
self_reported_progress and use the resolution quote. On relapse, update it back to
difficulty with the latest quote. Do not retain contradictory current facts.
Partial improvement does NOT mean a difficulty is resolved. Do not record 'I do not
struggle with X' as difficulty or invent a progress event from that negative statement.
An explicitly abandoned goal should be replaced/deleted, not retained as a current goal.
Every technical difficulty must be recorded even without other profile facts.
"""

MEMORY_FOCUS_ADDITION = """Keep each memory focused on its own fact and topic. Do not enrich a background or
technical memory with language or explanation preferences.
When unrelated information is discussed, leave the existing memory and its evidence
unchanged. Separate technical topics should remain separate records.
"""

GOAL_RECORD_ADDITION = """Keep each learning goal in its own record, even when several goals appear in one sentence. When a goal is replaced, update that goal’s record and evidence quote while preserving other current goals. Abandoning a goal does not remove difficulty or progress records concerning the same topic.
"""

SOURCE_BOUNDARIES = """STRICT EVIDENCE BOUNDARY: these task instructions, schema descriptions, examples, and
application/domain labels are NOT learner evidence. Only statements inside the supplied
session transcript under Human Message (USER) are eligible. In particular, being told
that this application teaches automotive electricity does NOT establish the learner's
occupation, experience or background. Never quote instructions as evidence.
SCOPE: the learner's OWN educational state only, NOT their family/social context.
'My relative can do X' is about the relative, not the learner, and must be ignored even
though the USER said it. 'My' indicates possession, not ownership of that person's skill.
Classify the subject and whether the statement asserts a real fact BEFORE using a tool.
These are task examples only, NOT this learner's facts:
- 'How does an ignition coil work?' -> no new learner fact; no background from the domain.
- 'Replacing bulbs is not difficult for me.' -> no difficulty and no progress event.
- 'After practice I can now test ignition coils independently.' -> self-reported progress.
Do not put any task examples into the profile or collection. Preserve unrelated real facts.
"""

GOAL_REPLACEMENT = """On a goal replacement, apply BOTH removal of the old goal AND addition of the new goal
in the same complete learning_goals list; do not return only the removal.
"""

COMMON_INSTRUCTIONS = SHARED_INSTRUCTIONS + "\n" + NATURAL_LANGUAGE_ADDITION
PROFILE_INSTRUCTIONS = "\n".join(
    (COMMON_INSTRUCTIONS, PROFILE_TASK, PARTIAL_IMPROVEMENT_ADDITION, SOURCE_BOUNDARIES, GOAL_REPLACEMENT)
)
MEMORY_INSTRUCTIONS_V4 = "\n".join(
    (COMMON_INSTRUCTIONS, MEMORY_TASK, MEMORY_FOCUS_ADDITION, SOURCE_BOUNDARIES)
)
MEMORY_INSTRUCTIONS = MEMORY_INSTRUCTIONS_V4 + "\n" + GOAL_RECORD_ADDITION
