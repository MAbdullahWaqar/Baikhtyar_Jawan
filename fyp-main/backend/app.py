import os
import json
import random
import sys
import traceback
from functools import wraps
from hashlib import sha256
from pathlib import Path
from typing import Tuple, Any
from datetime import datetime, timezone
UTC = timezone.utc
from flask import Flask, jsonify, request
from flask_cors import CORS
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo import ASCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError
from pydantic import ValidationError
from dotenv import load_dotenv
import bcrypt
import re
from uuid import uuid4

_BACKEND_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _BACKEND_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

load_dotenv(_BACKEND_DIR / ".env")
from language_layer import (
  Language, LanguageLayerError, has_arabic_letters, localize_reply, localize_texts,
  normalize_input, normalize_inputs, reply_language,
)
from learner_session import issue_session, learner_key, signed_in_user
from local_inference import LLAMA_CPP_BASE_URL
from onboarding import DEFAULT_ONBOARDING_LANGUAGE, LearnerOnboarding, OnboardingDraft
from auth_security import AttemptLimiter, verify_or_burn_time
from auth_validation import AuthError, phone_variants, validate_registration
from email_verification import (
  hash_token, new_token, send_verification_email, verification_link, verification_required,
)
from tutor_archive import TutorArchive
from tutor_history import day_messages, english_day_context, session_summaries, without_evidence_labels
from tutor_memory import configured as memory_configured, tutor_memory

# Availability is established per request, not gated by a hosted-provider API key.
LLM_AVAILABLE = bool(LLAMA_CPP_BASE_URL)

def _mark_llm_unavailable(err: Exception) -> None:
  print(f"[llama.cpp] Request failed ({type(err).__name__}); using per-request fallback.")

app = Flask(__name__)

# CORS: comma-separated origins. Browsers send Origin without a trailing slash — strip slashes here.
# Do NOT use resources={r"/api/*": ...}: in Python regex `*` only repeats `/`, so paths like
# `/api/login` never match and preflight OPTIONS gets no Access-Control-Allow-Origin (failed to fetch).
# Example Render env: CORS_ORIGIN=https://teachus-pk.vercel.app,http://localhost:3000
_cors_raw = os.getenv("CORS_ORIGIN", "http://localhost:3000,http://127.0.0.1:3000")


def _normalize_cors_origin(origin: str) -> str:
  o = origin.strip()
  return o[:-1] if o.endswith("/") else o


cors_origins = [_normalize_cors_origin(o) for o in _cors_raw.split(",") if o.strip()]
CORS(
  app,
  origins=cors_origins,
  supports_credentials=False,
  allow_headers=["Content-Type", "Authorization"],
  methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
)
print(f"[CORS] Allowed origins ({len(cors_origins)}): {cors_origins}")

# MongoDB configuration (reads from environment variables)
MONGO_URI = os.getenv("MONGODB_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGODB_DB", "teachus_fyp")

mongo_client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=2500)
db = mongo_client[MONGO_DB]
users: Collection = db["users"]
quiz_submissions: Collection = db["quiz_submissions"]
quiz_attempts: Collection = db["quiz_attempts"]
assessment_feedback: Collection = db["assessment_feedback"]
personalized_content: Collection = db["personalized_content"]
user_subtopics: Collection = db["user_subtopics"]
sparky_sessions: Collection = db["sparky_sessions"]
sparky_turns: Collection = db["sparky_turns"]
tutor_archive = TutorArchive(sparky_turns)
learner_onboarding = LearnerOnboarding(users)

# Sign-in and sign-up protection. Counts live in MongoDB (with expiry), so a restart does not reset them.
LOGIN_FAILURES_PER_EMAIL = 5      # per 15 minutes
LOGIN_FAILURES_PER_IP = 30        # per 15 minutes
SIGNUPS_PER_IP = 10               # per hour
RESENDS_PER_EMAIL = 3             # per hour
login_limiter = AttemptLimiter(db["auth_login_attempts"], window_seconds=15 * 60)
hourly_limiter = AttemptLimiter(db["auth_hourly_attempts"], window_seconds=60 * 60)


def _ensure_user_indexes() -> None:
  """One account per email, CNIC and phone number. Fields that are missing are ignored."""
  for field in ("email", "cnic", "phone"):
    try:
      users.create_index(
        field, unique=True, name=f"uniq_user_{field}",
        partialFilterExpression={field: {"$type": "string"}},
      )
    except Exception as error:  # existing duplicates (or MongoDB offline) must not stop the server
      print(f"[Auth] Unique index on users.{field} not created ({type(error).__name__}). "
            "If duplicate accounts exist, remove them and restart; sign-up still checks for duplicates.")


_ensure_user_indexes()

# Single source of truth for per-user subtopic learning artifacts & durable Sparky turns.
# Non-fatal when MongoDB is offline so standalone pedagogical endpoints still boot cleanly.
try:
  assessment_feedback.create_index("createdAt", expireAfterSeconds=86400)
  user_subtopics.create_index(
    [("userId", ASCENDING), ("course", ASCENDING), ("subtopic", ASCENDING)],
    unique=True,
    name="uniq_user_course_subtopic",
  )
  user_subtopics.create_index([("userId", ASCENDING), ("course", ASCENDING)], name="idx_user_course")
  user_subtopics.create_index([("userId", ASCENDING), ("studied", ASCENDING)], name="idx_user_studied")
  sparky_sessions.create_index(
    [("userId", ASCENDING), ("dateKey", ASCENDING)],
    unique=True,
    name="uniq_sparky_user_day",
  )
  sparky_turns.create_index([("learnerId", ASCENDING), ("dateKey", -1), ("createdAt", -1), ("_id", -1)])
  sparky_turns.create_index([("memory.status", ASCENDING), ("createdAt", ASCENDING)])
except Exception as _mongo_err:
  print(f"[MongoDB] Offline at startup ({_mongo_err}); standalone pedagogical endpoints remain available.")

LEVEL_QUIZ_MIX_ASSESS = {
  "easy": {"Easy": 4, "Intermediate": 1},
  "intermediate": {"Easy": 1, "Intermediate": 3, "Hard": 1},
  "advanced": {"Easy": 1, "Intermediate": 1, "Hard": 3},
}


def normalize_email(email: str) -> str:
  return email.strip().lower()


def _onboarding_required_response():
  return jsonify({"error": "Complete your learning profile to continue.", "code": "onboarding_required"}), 403


def learner_required(handler=None, *, allow_onboarding=False):
  def decorate(endpoint):
    @wraps(endpoint)
    def authenticated_handler(*args, **kwargs):
      user = signed_in_user(users)
      if not user:
        return jsonify({"error": "Sign in to continue."}), 401
      if user.get("onboardingRequired") and not allow_onboarding:
        return _onboarding_required_response()
      return endpoint(user, *args, **kwargs)

    return authenticated_handler

  return decorate if handler is None else decorate(handler)


def _wanted_content_language(user: dict | None) -> str:
  """Match dashboard / login: 'urdu' -> 'ur', 'roman_urdu' -> 'roman_urdu', else 'en'."""
  if not user:
    return "en"
  pl = str(user.get("preferredLanguage") or "english").strip().lower()
  if pl in ["roman_urdu", "roman", "roman urdu"]:
    return "roman_urdu"
  return "ur" if pl in ["urdu", "ur"] else "en"


def _learner_language(user: dict | None) -> Language:
  # An explicit account choice applies immediately, including while LangMem catches up.
  if user and user.get("preferredLanguageUpdatedAt"):
    return reply_language(user.get("preferredLanguage"))
  preference = None
  if user and memory_configured():
    try:
      preference = tutor_memory().profile(learner_key(user)).preferred_language
    except Exception as exc:
      print(f"[Language] Memory preference unavailable ({type(exc).__name__})")
  return reply_language(preference, _wanted_content_language(user))


def _save_language_preference(user: dict, language: str, decided_at: datetime) -> None:
  users.update_one({
    "_id": user["_id"],
    "$or": [{"preferredLanguageUpdatedAt": {"$exists": False}},
            {"preferredLanguageUpdatedAt": {"$lte": decided_at}}],
  }, {"$set": {"preferredLanguage": language, "preferredLanguageUpdatedAt": decided_at}})


def _infer_content_language_from_text(body: str | None) -> str | None:
  """
  If `contentLanguage` was never stored (legacy rows), infer ur vs en from script mix
  so we do not wipe Urdu cache as "English" and force regeneration.
  """
  if not body or not isinstance(body, str):
    return None
  sample = body[:14000]
  alpha = sum(1 for c in sample if c.isalpha())
  if alpha < 24:
    return None
  arabic_script = 0
  for c in sample:
    o = ord(c)
    if (
      0x0600 <= o <= 0x06FF
      or 0x0750 <= o <= 0x077F
      or 0x08A0 <= o <= 0x08FF
      or 0xFB50 <= o <= 0xFDFF
      or 0xFE70 <= o <= 0xFEFF
    ):
      arabic_script += 1
  latin = sum(1 for c in sample if ("A" <= c <= "Z") or ("a" <= c <= "z"))
  if arabic_script >= 18 and arabic_script / max(alpha, 1) >= 0.14:
    return "ur"
  if latin >= 40 and latin / max(alpha, 1) >= 0.5:
    return "en"
  return None


def _effective_stored_content_language(doc: dict | None) -> str:
  """Prefer explicit contentLanguage; else infer from stored HTML/Markdown body."""
  if not doc:
    return "en"
  explicit = doc.get("contentLanguage")
  if explicit in ("ur", "en", "urdu", "english", "roman_urdu"):
    return explicit
  body = doc.get("content") or ""
  return _infer_content_language_from_text(body) or "en"


def _maybe_backfill_content_language(doc: dict | None) -> None:
  """Persist inferred language once for legacy documents (missing contentLanguage)."""
  if not doc or doc.get("contentLanguage") in ("ur", "en", "urdu", "english", "roman_urdu"):
    return
  inferred = _infer_content_language_from_text(doc.get("content") or "")
  if inferred not in ("ur", "en") or not doc.get("_id"):
    return
  try:
    user_subtopics.update_one({"_id": doc["_id"]}, {"$set": {"contentLanguage": inferred}})
  except Exception as e:
    print(f"[user_subtopics] contentLanguage backfill skipped: {e}")

def _subtopic_query(user_id: str, email: str, course: str, subtopic: str) -> dict:
  query = {"course": course, "subtopic": subtopic}
  if user_id:
    query["userId"] = user_id
  elif email:
    query["userId"] = email  # fallback for older accounts without userId
  return query

def hash_password(password: str) -> bytes:
  return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())

_DATE_KEY_OK = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _sanitize_date_key(s: str) -> str | None:
  s = (s or "").strip()
  if _DATE_KEY_OK.fullmatch(s):
    return s
  return None


def _flatten_qa_map(qa_map: dict[str, Any]) -> list[dict[str, Any]]:
  out: list[dict[str, Any]] = []
  for _, sources in (qa_map or {}).items():
    if not isinstance(sources, list):
      continue
    for src in sources:
      if not isinstance(src, dict):
        continue
      url = (src.get("url") or "").strip()
      pairs = src.get("qa_pairs") or []
      if not isinstance(pairs, list):
        continue
      for qa in pairs:
        if not isinstance(qa, dict):
          continue
        qtxt = (qa.get("Question") or qa.get("question") or "").strip()
        ans = (qa.get("Answer") or qa.get("answer") or "").strip()
        if not qtxt:
          continue
        out.append(
          {
            "question": qtxt,
            "modelAnswer": ans,
            "answer": ans,
            "difficulty": (qa.get("Difficulty") or qa.get("difficulty") or "Easy"),
            "knowledgeDimension": (qa.get("KnowledgeDimension") or qa.get("knowledgeDimension") or "Factual"),
            "sourceUrl": url or "",
          }
        )
  return out


def _course_qa_paths(course: str) -> list[Path]:
  root = _PROJECT_ROOT
  if course == "Course 1":
    return [root / "content1" / "Course1QAs.json"]
  if course == "Course 2":
    return [root / "content2" / "Course2QAs.json"]
  if course == "Course 3":
    return [
      root / "content3" / "Course3-1" / "Course3-1QAs.json",
      root / "content3" / "Course3-2" / "Course3-2QAs.json",
    ]
  return []


def _load_all_assessment_pairs(course: str) -> list[dict[str, Any]]:
  merged: list[dict[str, Any]] = []
  for pth in _course_qa_paths(course):
    try:
      if not pth.is_file():
        continue
      with open(pth, encoding="utf-8") as f:
        qa_map = json.load(f)
      merged.extend(_flatten_qa_map(qa_map))
    except (OSError, json.JSONDecodeError) as exc:
      print(f"[Assessment] Skip QA file {pth}: {exc}")
  return merged


def _shuffle_assessment_by_level(all_pairs: list[dict[str, Any]], level_key: str) -> list[dict[str, Any]]:
  mix = LEVEL_QUIZ_MIX_ASSESS.get(level_key) or LEVEL_QUIZ_MIX_ASSESS["easy"]
  selected: list[dict[str, Any]] = []
  remaining = list(all_pairs)
  random.shuffle(remaining)

  def pop_first_match(difficulty: str) -> dict[str, Any] | None:
    for i, x in enumerate(remaining):
      if (x.get("difficulty") or "") == difficulty:
        return remaining.pop(i)
    return None

  for difficulty, count in mix.items():
    for _ in range(count):
      if len(selected) >= 5:
        break
      got = pop_first_match(difficulty)
      if got:
        selected.append(got)

  while len(selected) < 5 and remaining:
    selected.append(remaining.pop(0))

  random.shuffle(selected)
  return selected[:5]


@app.route("/api/health", methods=["GET"])
def health():
  return jsonify({"status": "ok"}), 200


def _session_user(user: dict, preferred_language: Language) -> dict:
  course = user.get("course") or user.get("courseEnrolled")
  return {
    "userId": user.get("userId", ""),
    "sessionToken": issue_session(user),
    "firstName": user.get("firstName", ""),
    "lastName": user.get("lastName", ""),
    "email": user["email"],
    "city": user.get("city", ""),
    "region": user.get("region") or user.get("city", ""),
    "phone": user.get("phone", ""),
    "cnic": user.get("cnic", ""),
    "course": course,
    "courseEnrolled": course,
    "level": user.get("level", "easy"),
    "personalizationScore": user.get("personalizationScore", 40),
    "preferredLanguage": preferred_language,
    "onboardingRequired": bool(user.get("onboardingRequired")),
    "emailVerified": user.get("emailVerified", True),  # accounts made before verification existed
    "lastSubTopicStudied": user.get("lastSubTopicStudied"),
    "currentTopic": user.get("currentTopic"),
    "createdAt": user.get("createdAt").isoformat() if user.get("createdAt") else None,
  }


def _auth_error(error: AuthError):
  return jsonify({"error": error.message, "code": error.code, "field": error.field}), error.status


def _too_many(seconds: int):
  minutes = max(1, -(-seconds // 60))
  response = jsonify({
    "error": f"Too many attempts. Please try again in about {minutes} minute{'s' if minutes != 1 else ''}.",
    "code": "too_many_attempts", "retryAfter": seconds,
  })
  response.status_code = 429
  response.headers["Retry-After"] = str(seconds)
  return response


def _client_ip() -> str:
  return request.remote_addr or "unknown"


def _ensure_account_is_new(clean: dict) -> None:
  if users.find_one({"email": clean["email"]}, {"_id": 1}):
    raise AuthError("email_taken", "email", "An account with this email already exists.", 409)
  if users.find_one({"cnic": clean["cnic"]}, {"_id": 1}):
    raise AuthError("cnic_taken", "cnic", "An account with this CNIC already exists.", 409)
  if users.find_one({"phone": {"$in": phone_variants(clean["phone"])}}, {"_id": 1}):
    raise AuthError("phone_taken", "phone", "An account with this phone number already exists.", 409)


def _issue_verification(user_id, email: str) -> bool:
  """Create a fresh one-time link for the account and send it. Returns whether an email went out."""
  raw, token_hash, expires = new_token()
  users.update_one({"_id": user_id}, {"$set": {"emailVerification": {"tokenHash": token_hash, "expiresAt": expires}}})
  return send_verification_email(email, verification_link(raw))


@app.route("/api/register", methods=["POST"])
def register():
  try:
    clean = validate_registration(request.get_json(silent=True))
  except AuthError as error:
    return _auth_error(error)

  # Counted once the data is well formed, so typos never lock anyone out but mass sign-up and
  # "does this CNIC exist?" probing are slowed down.
  signup_key = f"signup:{_client_ip()}"
  wait = hourly_limiter.retry_after(signup_key, SIGNUPS_PER_IP)
  if wait:
    return _too_many(wait)
  hourly_limiter.record(signup_key)

  try:
    _ensure_account_is_new(clean)
  except AuthError as error:
    return _auth_error(error)

  preferred_language = reply_language(request.get_json(silent=True).get("preferredLanguage"), DEFAULT_ONBOARDING_LANGUAGE)
  user = {
    "name": f"{clean['firstName']} {clean['lastName']}".strip(),
    "firstName": clean["firstName"],
    "lastName": clean["lastName"],
    "city": clean["city"],
    "region": clean["city"],  # region/city in Pakistan
    "cnic": clean["cnic"],
    "phone": clean["phone"],
    "course": None,
    "courseEnrolled": None,
    "level": "easy",
    "personalizationScore": 40,
    "preferredLanguage": preferred_language,
    "onboardingRequired": True,
    "emailVerified": False,
    "lastSubTopicStudied": None,
    "currentTopic": None,
    "userId": str(random.randint(10_000_000, 99_999_999)),
    "email": clean["email"],
    "passwordHash": hash_password(clean["password"]),
    "createdAt": datetime.now(UTC),
  }
  try:
    user["_id"] = users.insert_one(user).inserted_id
  except DuplicateKeyError as error:
    # Two sign-ups raced past the checks above; the unique index caught the second.
    taken = next((f for f in ("email", "cnic", "phone") if f in str((error.details or {}).get("keyPattern", error))), "email")
    return _auth_error(AuthError(f"{taken}_taken", taken, f"An account with this {taken} already exists.", 409))

  emailed = _issue_verification(user["_id"], user["email"])
  return jsonify({
    "message": "Account created successfully.",
    "emailVerificationSent": emailed,
    "user": _session_user(user, preferred_language),
  }), 201


@app.route("/api/login", methods=["POST"])
def login():
  body = request.get_json(silent=True) or {}
  email_value, password = body.get("email", ""), body.get("password", "")
  if not isinstance(email_value, str) or not isinstance(password, str):
    return _auth_error(AuthError("invalid_payload", None, "Email and password must be text."))
  email = normalize_email(email_value)
  preferred_language = (body.get("preferredLanguage") or "").strip().lower() if isinstance(body.get("preferredLanguage"), str) else ""

  if not email or not password:
    return jsonify({"error": "Email and password are required.", "code": "missing_field"}), 400
  if len(email) > 254 or len(password) > 200:
    return jsonify({"error": "Invalid email or password.", "code": "invalid_credentials"}), 401

  email_key, ip_key = f"login:{email}", f"login-ip:{_client_ip()}"
  wait = max(
    login_limiter.retry_after(email_key, LOGIN_FAILURES_PER_EMAIL),
    login_limiter.retry_after(ip_key, LOGIN_FAILURES_PER_IP),
  )
  if wait:
    return _too_many(wait)

  user = users.find_one({"email": email})
  if not verify_or_burn_time(password, user):
    login_limiter.record(email_key)
    login_limiter.record(ip_key)
    return jsonify({"error": "Invalid email or password.", "code": "invalid_credentials"}), 401
  login_limiter.clear(email_key)

  if verification_required() and user.get("emailVerified") is False:
    return jsonify({
      "error": "Please verify your email address before signing in. Check your inbox for the link.",
      "code": "email_not_verified",
    }), 403

  if preferred_language in {"english", "urdu", "roman_urdu"}:
    _save_language_preference(user, preferred_language, datetime.now(UTC))
  else:
    preferred_language = _learner_language(user)

  return jsonify({"message": "Login successful.", "user": _session_user(user, preferred_language)}), 200


@app.route("/api/verify-email", methods=["POST"])
def verify_email():
  token = (request.get_json(silent=True) or {}).get("token")
  if not isinstance(token, str) or not 20 <= len(token) <= 200:
    return jsonify({"error": "This verification link is not valid.", "code": "invalid_token"}), 400
  now = datetime.now(UTC)
  user = users.find_one({
    "emailVerification.tokenHash": hash_token(token),
    "emailVerification.expiresAt": {"$gt": now},
  })
  if not user:
    return jsonify({"error": "This verification link is invalid or has expired.", "code": "invalid_token"}), 400
  users.update_one({"_id": user["_id"]}, {"$set": {"emailVerified": True, "emailVerifiedAt": now}, "$unset": {"emailVerification": ""}})
  return jsonify({"message": "Email verified."}), 200


@app.route("/api/resend-verification", methods=["POST"])
def resend_verification():
  value = (request.get_json(silent=True) or {}).get("email", "")
  if not isinstance(value, str) or not value.strip() or len(value) > 254:
    return _auth_error(AuthError("invalid_email", "email", "Enter a valid email address, like name@example.com."))
  email = normalize_email(value)
  for key in (f"resend:{email}", f"resend-ip:{_client_ip()}"):
    wait = hourly_limiter.retry_after(key, RESENDS_PER_EMAIL if key.startswith("resend:") else 10)
    if wait:
      return _too_many(wait)
  hourly_limiter.record(f"resend:{email}")
  hourly_limiter.record(f"resend-ip:{_client_ip()}")

  user = users.find_one({"email": email})
  if user and user.get("emailVerified") is False:
    _issue_verification(user["_id"], email)
  # The same answer either way, so this cannot be used to find out which emails have accounts.
  return jsonify({"message": "If that account needs verification, a new link has been sent."}), 200


def _onboarding_status(user, *, retry=False):
  state = learner_onboarding.status(user, retry=retry)
  if state["status"] == "complete":
    current = users.find_one({"_id": user["_id"]})
    state["user"] = _session_user(current, _learner_language(current))
  return jsonify(state), 202 if state["status"] == "processing" else 200


def _onboarding_unavailable(error):
  app.logger.warning("Onboarding unavailable (%s)", type(error).__name__)
  return jsonify({"error": "Profile setup is temporarily unavailable.", "code": "unavailable"}), 503


@app.route("/api/onboarding", methods=["GET"])
@learner_required(allow_onboarding=True)
def get_onboarding(user):
  try:
    return _onboarding_status(user)
  except Exception as error:
    return _onboarding_unavailable(error)


@app.route("/api/onboarding", methods=["PUT"])
@learner_required(allow_onboarding=True)
def save_onboarding(user):
  try:
    draft = OnboardingDraft.model_validate(request.get_json(silent=True))
    return _onboarding_status(learner_onboarding.save_draft(user, draft))
  except ValidationError:
    return jsonify({"error": "Check your onboarding answers.", "code": "invalid_answers"}), 400
  except Exception as error:
    return _onboarding_unavailable(error)


@app.route("/api/onboarding", methods=["POST"])
@learner_required(allow_onboarding=True)
def submit_onboarding(user):
  try:
    if user.get("onboardingRequired") and not user.get("onboardingSubmission"):
      draft = OnboardingDraft.model_validate(request.get_json(silent=True))
      if not draft.complete:
        return jsonify({"error": "Complete the required answers.", "code": "incomplete_answers"}), 400
      user = learner_onboarding.submit(user, draft)
    return _onboarding_status(user, retry=request.args.get("retry") == "1")
  except ValidationError:
    return jsonify({"error": "Check your onboarding answers.", "code": "invalid_answers"}), 400
  except LanguageLayerError:
    return jsonify({"error": "We could not prepare your written answers. Try again.", "code": "translation_failed"}), 503
  except Exception as error:
    return _onboarding_unavailable(error)

VALID_COURSES = {"Course 1", "Course 2", "Course 3"}

@app.route("/api/enroll", methods=["POST"])
@learner_required
def enroll(user):
  body = request.get_json(silent=True) or {}
  course = body.get("course", "").strip()

  if not course or course not in VALID_COURSES:
    return jsonify({"error": "Invalid course. Must be Course 1, Course 2, or Course 3."}), 400

  fields = {"course": course, "courseEnrolled": course}
  if (user.get("course") or user.get("courseEnrolled")) != course:
    fields.update(lastSubTopicStudied=None, currentTopic=None)
  users.update_one({"_id": user["_id"]}, {"$set": fields})
  updated = {**user, **fields}
  return jsonify({
    "message": "Enrollment successful.",
    "user": {
      "userId": updated.get("userId", ""),
      "course": course,
      "courseEnrolled": course,
      "lastSubTopicStudied": updated.get("lastSubTopicStudied"),
      "currentTopic": updated.get("currentTopic"),
    },
  }), 200

@app.route("/api/user/progress", methods=["POST"])
@learner_required
def update_progress(user):
  body = request.get_json(silent=True) or {}
  last_sub_topic = body.get("lastSubTopicStudied")
  current_topic = body.get("currentTopic")

  update = {}
  if last_sub_topic is not None:
    update["lastSubTopicStudied"] = last_sub_topic
  if current_topic is not None:
    update["currentTopic"] = current_topic
  if not update:
    return jsonify({"error": "lastSubTopicStudied or currentTopic required."}), 400

  result = users.update_one({"_id": user["_id"]}, {"$set": update})
  if result.matched_count == 0:
    return jsonify({"error": "User not found."}), 404
  return jsonify({"message": "Progress updated."}), 200

@app.route("/api/user/language", methods=["POST"])
@learner_required
def set_language(user):
  body = request.get_json(silent=True) or {}
  preferred_language = (body.get("preferredLanguage") or "").strip().lower()
  if preferred_language not in {"english", "urdu", "roman_urdu"}:
    return jsonify({"error": "Choose English, Urdu, or Roman Urdu."}), 400
  _save_language_preference(user, preferred_language, datetime.now(UTC))
  return jsonify({"preferredLanguage": preferred_language}), 200

@app.route("/api/user/subtopic/status", methods=["POST"])
@learner_required
def upsert_subtopic_status(user):
  body = request.get_json(silent=True) or {}
  course = body.get("course", "").strip()
  topic = body.get("topic", "").strip()
  subtopic_name = body.get("subtopicName", "").strip()
  studied = bool(body.get("studied", True))
  content = body.get("content")
  quiz = body.get("quiz")
  force_content_overwrite = bool(body.get("forceContentOverwrite", False))
  force_quiz_overwrite = bool(body.get("forceQuizOverwrite", False))

  if not course or course not in VALID_COURSES:
    return jsonify({"error": "Valid course is required."}), 400
  if not subtopic_name:
    return jsonify({"error": "subtopicName is required."}), 400
  if content is not None and not isinstance(content, str):
    return jsonify({"error": "content must be a string when provided."}), 400
  if quiz is not None and not isinstance(quiz, dict):
    return jsonify({"error": "quiz must be an object when provided."}), 400

  user_query = {"_id": user["_id"]}
  resolved_user_id = user.get("userId") or user.get("email")
  if not resolved_user_id:
    return jsonify({"error": "User identifier missing."}), 500

  now = datetime.now(UTC)
  doc_query = {"userId": resolved_user_id, "course": course, "subtopic": subtopic_name}
  existing = user_subtopics.find_one(doc_query)

  existing_content = (existing or {}).get("content") or ""
  has_existing_content = isinstance(existing_content, str) and bool(existing_content.strip())
  has_english_content = bool((existing or {}).get("englishContent"))
  has_existing_quiz = isinstance((existing or {}).get("quiz"), dict) and bool((existing or {}).get("quiz"))

  set_fields = {
    "studied": studied,
    "lastViewedAt": now,
    "topic": topic,
  }

  # Content update policy:
  # - do not overwrite existing content unless forceContentOverwrite=true
  # - set contentGenerated in $set only (never in $setOnInsert) to avoid conflicts
  if has_english_content:
    set_fields["contentGenerated"] = True
  elif isinstance(content, str) and content.strip():
    if (not has_existing_content) or force_content_overwrite:
      set_fields["content"] = content
      set_fields["contentGenerated"] = True
      set_fields["contentLanguage"] = _wanted_content_language(user)
    else:
      set_fields["contentGenerated"] = True
  else:
    set_fields["contentGenerated"] = has_existing_content

  # Quiz update policy:
  # - do not overwrite an already-attempted quiz unless forceQuizOverwrite=true
  if isinstance(quiz, dict) and quiz:
    if (not has_existing_quiz) or force_quiz_overwrite:
      set_fields["quiz"] = quiz

  set_on_insert_fields = {
    "createdAt": now,
    "userId": resolved_user_id,
    "course": course,
    "subtopic": subtopic_name,
  }

  result = user_subtopics.update_one(
    doc_query,
    {
      "$set": set_fields,
      "$setOnInsert": set_on_insert_fields,
    },
    upsert=True,
  )

  users.update_one(
    user_query,
    {"$set": {"currentTopic": subtopic_name, **({"lastSubTopicStudied": subtopic_name} if studied else {})}},
  )

  response = {
    "message": "Subtopic status upserted successfully.",
    "matchedCount": result.matched_count,
    "modifiedCount": result.modified_count,
    "upsertedId": str(result.upserted_id) if result.upserted_id else None,
    "contentUpdated": "content" in set_fields,
    "quizUpdated": "quiz" in set_fields,
    "contentGenerated": bool(set_fields.get("contentGenerated", False)),
  }
  return jsonify(response), 200

@app.route("/api/user/course-progress", methods=["POST"])
@learner_required
def get_course_progress(user):
  body = request.get_json(silent=True) or {}
  course = body.get("course", "").strip()
  if not course or course not in VALID_COURSES:
    return jsonify({"error": "Valid course is required."}), 400
  resolved_user_id = user.get("userId") or user.get("email")
  docs = list(user_subtopics.find({"userId": resolved_user_id, "course": course}))
  studied_subtopics = [d.get("subtopic") for d in docs if d.get("studied")]
  subtopics = {
    d.get("subtopic"): {
      "studied": bool(d.get("studied")),
      "lastViewedAt": d.get("lastViewedAt"),
      "hasContent": bool(d.get("contentGenerated")),
      "hasQuiz": bool(d.get("quiz")),
    }
    for d in docs
  }
  return jsonify({"studiedSubtopics": studied_subtopics, "subtopics": subtopics}), 200

@app.route("/api/user/course-progress/init", methods=["POST"])
@learner_required
def init_course_progress(user):
  body = request.get_json(silent=True) or {}
  course = body.get("course", "").strip()
  subtopics = body.get("subtopics", [])
  if not course or course not in VALID_COURSES:
    return jsonify({"error": "Valid course is required."}), 400
  if not isinstance(subtopics, list):
    return jsonify({"error": "subtopics array is required."}), 400

  resolved_user_id = user.get("userId") or user.get("email")
  now = datetime.utcnow()
  for name in subtopics:
    if not isinstance(name, str) or not name.strip():
      continue
    user_subtopics.update_one(
      {"userId": resolved_user_id, "course": course, "subtopic": name.strip()},
      {
        "$setOnInsert": {
          "topic": "",
          "studied": False,
          "contentGenerated": False,
          "content": "",
          "quiz": {},
          "createdAt": now,
          "lastViewedAt": now,
        }
      },
      upsert=True,
    )
  return jsonify({"message": "Course progress initialized."}), 200

@app.route("/api/user/dashboard-summary", methods=["POST"])
@learner_required
def dashboard_summary(user):
  course = user.get("course") or user.get("courseEnrolled")
  resolved_user_id = user.get("userId") or user.get("email")
  docs = list(user_subtopics.find({"userId": resolved_user_id, "course": course})
              .sort([("quiz.submittedAt", ASCENDING), ("_id", ASCENDING)]))
  studied = [
    {"title": d.get("subtopic"), "lastViewedAt": d.get("lastViewedAt")}
    for d in docs
    if d.get("studied")
  ]
  quizzes_attempted = sum(1 for d in docs if isinstance(d.get("quiz"), dict) and d.get("quiz"))
  quiz_scores = [
    float((d.get("quiz") or {}).get("score"))
    for d in docs
    if isinstance(d.get("quiz"), dict) and isinstance((d.get("quiz") or {}).get("score"), (int, float))
  ]
  average_score = round(sum(quiz_scores) / len(quiz_scores), 2) if quiz_scores else 0.0
  recent_scores = quiz_scores[-5:]
  return jsonify({
    "quizzesAttempted": quizzes_attempted,
    "studiedSubtopics": studied,
    "averageQuizScore": average_score,
    "recentQuizScores": recent_scores,
    "personalizationScore": float(user.get("personalizationScore", 40)),
    "level": _normalize_level(user.get("level")),
  }), 200

def _fallback_quiz_judge(items: list[dict]) -> list[dict]:
  """
  Local, non-LLM fallback grading when llama.cpp quota is exhausted.
  Very simple heuristic:
  - Empty or extremely short answer -> 0 marks.
  - High word overlap with model answer -> 8–10.
  - Some overlap -> 4–7.
  - Otherwise -> 1–3.
  Suggestions are generic, teacher-like messages.
  """
  results: list[dict] = []

  for it in items:
    model = (it.get("modelAnswer") or "").lower().strip()
    user = (it.get("userAnswer") or "").lower().strip()

    if not user:
      marks = 0
      suggestion = "You did not provide an answer. Try to write at least a few lines in your own words."
      results.append({"marks": marks, "suggestion": suggestion})
      continue

    if len(user) < 10:
      marks = 1
      suggestion = "Your answer is too short. Explain in full sentences what should be done and why."
      results.append({"marks": marks, "suggestion": suggestion})
      continue

    # Token-based overlap
    def tokens(text: str) -> set[str]:
      return {t for t in re.split(r"[^a-z0-9]+", text) if len(t) > 3}

    model_tokens = tokens(model)
    user_tokens = tokens(user)
    common = model_tokens.intersection(user_tokens)
    overlap = len(common) / max(len(model_tokens) or 1, 1)

    if overlap >= 0.6:
      marks = 9
      suggestion = "Good answer. You covered the main safety points and explained them clearly. You can add one or two workshop examples to make it even stronger."
    elif overlap >= 0.3:
      marks = 6
      suggestion = "You mentioned some correct ideas, but you missed a few key details. Re-read the model answer and focus on the exact steps and safety checks."
    else:
      marks = 3
      suggestion = "Your answer is not closely matching the expected explanation. Review the topic again, especially the sequence of steps and the important safety rules."

    results.append({"marks": marks, "suggestion": suggestion})

  return results

def _judge_english_quiz(items: list[dict], *, from_catalog: bool = False) -> tuple[list[dict], list[dict], str | None, bool]:
  english_items = [{
    "question": item.get("question") or "",
    "modelAnswer": item.get("modelAnswer") or "",
    "userAnswer": item.get("userAnswer") or "",
    "difficulty": item.get("difficulty") or "Easy",
    "knowledgeDimension": item.get("knowledgeDimension") or "Factual",
  } for item in items]
  fields = [(item, key) for item in english_items for key in ("question", "modelAnswer", "userAnswer")
            if key == "userAnswer" or not from_catalog or has_arabic_letters(item[key])]
  normalized = normalize_inputs([item[key] for item, key in fields])
  for (item, key), text in zip(fields, normalized):
    item[key] = text.english_text if text else ""

  if LLM_AVAILABLE:
    try:
      from llm_service import judge_quiz
      results, level_context = judge_quiz(english_items)
      if len(results) != len(items):
        raise ValueError("Incorrect number of quiz results.")
      return english_items, results, level_context, False
    except Exception as exc:
      _mark_llm_unavailable(exc)
  return english_items, _fallback_quiz_judge(english_items), None, True


def _quiz_feedback(english_results: list[dict], language: Language) -> tuple[list[dict], bool]:
  try:
    suggestions = localize_texts([item["suggestion"] for item in english_results], language)
  except LanguageLayerError:
    return _marks_only(english_results), True
  return [{**item, "suggestion": suggestion} for item, suggestion in zip(english_results, suggestions)], False


def _marks_only(results: list[dict]) -> list[dict]:
  return [{"marks": item["marks"], "suggestion": ""} for item in results]


def _quiz_items_valid(items) -> bool:
  return isinstance(items, list) and bool(items) and all(
    isinstance(item, dict) and all(isinstance(item.get(key, ""), str) for key in ("question", "modelAnswer", "userAnswer"))
    for item in items
  )


def _normalize_level(level: str | None) -> str:
  lv = (level or "").strip().lower()
  if lv == "hard":
    return "advanced"
  if lv in {"easy", "intermediate", "advanced"}:
    return lv
  return "easy"

def _target_level_for_score(personalization_score: float) -> str:
  if personalization_score > 65:
    return "advanced"
  if personalization_score > 40:
    return "intermediate"
  return "easy"

def _score_delta_from_quiz_percent(quiz_percent: float) -> int:
  """
  >50 increases, <50 decreases, 50 stays stable.
  Delta is clamped to prevent one-quiz jumps.
  """
  raw = (quiz_percent - 50.0) / 10.0
  return max(-5, min(5, round(raw)))

def _next_level_with_stability(current_level: str, target_level: str, recent_targets: list[str]) -> tuple[str, list[str], bool]:
  """
  Apply 2-of-last-3 consistency before changing level.
  """
  normalized_targets = [_normalize_level(x) for x in recent_targets if isinstance(x, str)]
  normalized_targets.append(_normalize_level(target_level))
  normalized_targets = normalized_targets[-3:]

  counts = {
    "easy": normalized_targets.count("easy"),
    "intermediate": normalized_targets.count("intermediate"),
    "advanced": normalized_targets.count("advanced"),
  }
  strongest = max(counts, key=counts.get)
  should_change = counts[strongest] >= 2 and strongest != current_level
  return (strongest if should_change else current_level), normalized_targets, should_change

def _local_personalize_content(
  topic_name: str,
  base_content: str,
  user_level: str,
  previous_quiz_feedback: str,
  last_topic_recap: str,
) -> str:
  """Adapt the English course material when inference is unavailable."""
  level = _normalize_level(user_level)

  heading = {
    "easy": "Beginner-Friendly Personalized Notes",
    "intermediate": "Intermediate Personalized Notes",
    "advanced": "Advanced Personalized Notes",
  }.get(level, "Personalized Notes")
  focus = {
    "easy": "Focus on core definitions, basic checks, and safe step-by-step practice.",
    "intermediate": "Focus on diagnosis flow, cause-effect analysis, and practical interpretation.",
    "advanced": "Focus on deeper analysis, optimization choices, and professional troubleshooting judgment.",
  }.get(level, "")

  weak_area = (previous_quiz_feedback or "").strip()
  recap = (last_topic_recap or "").strip()
  recap_line = f"- Previous topic recap: {recap}" if recap else "- Previous topic recap: Not available."
  weak_line = f"- Weak areas to reinforce: {weak_area}" if weak_area else "- Weak areas to reinforce: General revision and applied understanding."

  return (
    f"## {heading}\n\n"
    f"### Topic: {topic_name}\n\n"
    f"### Personalization Focus\n"
    f"{focus}\n\n"
    f"### Learning Context\n"
    f"{recap_line}\n"
    f"{weak_line}\n\n"
    f"### Personalized Lesson\n"
    f"{(base_content or '').strip()}\n\n"
    f"### Practice Guidance\n"
    f"- Review this topic once quickly, then explain it in your own words.\n"
    f"- Solve one practical scenario and note where you were uncertain.\n"
    f"- Revisit the weak area notes after practice for retention.\n"
  ).strip()

_REFERENCE_COPY = {
  "english": ("Personalized Recommendation Resources", "Recommended resources for this lesson.",
              "Recommended resource", "No external resources were available."),
  "urdu": ("ذاتی تجویز کردہ وسائل", "اس سبق کے لیے تجویز کردہ وسائل۔",
           "تجویز کردہ وسیلہ", "کوئی بیرونی وسیلہ دستیاب نہیں تھا۔"),
  "roman_urdu": ("Tajweez Karda Taleemi Zarae", "Is sabaq ke liye tajweez karda zarae.",
                 "Tajweez karda zariya", "Koi baironi zariya dastiyab nahin tha."),
}


def _append_reference_resource_section(content: str, resources: list[dict], language: Language) -> str:
  """
  Append a compact reference/resource box at the end of generated content.
  The resources are selected via embedding similarity (cosine-style semantic retrieval).
  """
  base = (content or "").rstrip()
  heading, intro, default_label, no_refs = _REFERENCE_COPY[language]
  marker = f"### {heading}"
  if marker in base:
    return base
  lines = [marker, intro]
  for i, item in enumerate(resources, start=1):
    url = (item or {}).get("url", "").strip()
    topic = (item or {}).get("topic", "").strip()
    if not url:
      continue
    label = topic if topic else f"{default_label} {i}"
    lines.append(f"- [{label}]({url})")

  # Fall back gracefully when no URLs are available.
  if len(lines) <= 2:
    lines.append(no_refs)
  return f"{base}\n\n" + "\n".join(lines)

def _resources_from_rag_chunks(rag_chunks: list[dict], top_k: int = 5) -> list[dict]:
  out: list[dict] = []
  seen = set()
  for c in rag_chunks or []:
    url = str((c or {}).get("url", "")).strip()
    topic = str((c or {}).get("topic", "")).strip()
    if not url or url in seen:
      continue
    seen.add(url)
    out.append({"url": url, "topic": topic})
    if len(out) >= top_k:
      break
  return out

def _resources_from_text_urls(text: str, top_k: int = 5) -> list[dict]:
  out: list[dict] = []
  seen = set()
  for m in re.findall(r"https?://[^\s\)\]]+", text or ""):
    url = m.strip().rstrip(".,;")
    if not url or url in seen:
      continue
    seen.add(url)
    out.append({"url": url, "topic": "Recommended resource"})
    if len(out) >= top_k:
      break
  return out

def _merge_resources(*sources: list[dict], top_k: int = 5) -> list[dict]:
  merged: list[dict] = []
  seen = set()
  for src in sources:
    for item in src or []:
      url = str((item or {}).get("url", "")).strip()
      topic = str((item or {}).get("topic", "")).strip()
      if not url or url in seen:
        continue
      seen.add(url)
      merged.append({"url": url, "topic": topic})
      if len(merged) >= top_k:
        return merged
  return merged

@app.route("/api/quiz/judge", methods=["POST"])
def quiz_judge():
  """Grade an assessment in English and return feedback in the learner profile language."""
  body = request.get_json(silent=True) or {}
  items = body.get("items")
  if not _quiz_items_valid(items):
    return jsonify({"error": "items must contain questions and text answers."}), 400
  user = signed_in_user(users)
  if not user and request.headers.get("Authorization"):
    return jsonify({"error": "Sign in again to grade the assessment."}), 401
  if user and user.get("onboardingRequired"):
    return _onboarding_required_response()
  try:
    _, english_results, level_context, fallback = _judge_english_quiz(items)
  except LanguageLayerError:
    return jsonify({"error": "Answer language processing is temporarily unavailable. Try again."}), 503
  language = _learner_language(user)
  results, pending = _quiz_feedback(english_results, language)
  feedback_id = None
  if pending and user:
    feedback_id = uuid4().hex
    assessment_feedback.insert_one({
      "_id": feedback_id, "learnerId": learner_key(user), "englishResults": english_results,
      "replyLanguage": language, "createdAt": datetime.now(UTC),
    })
  return jsonify({
    "results": results,
    "levelContext": level_context if language == "english" else None,
    "judgeFallback": fallback,
    "replyLanguage": language,
    "translationPending": pending,
    "feedbackId": feedback_id,
  }), 200


@app.route("/api/quiz/judge/<feedback_id>/localize", methods=["POST"])
@learner_required
def localize_assessment_feedback(user, feedback_id):
  key = {"_id": feedback_id, "learnerId": learner_key(user)}
  saved = assessment_feedback.find_one(key)
  if not saved:
    return jsonify({"error": "Assessment feedback was not found."}), 404
  language = saved["replyLanguage"]
  if "results" in saved:
    results, pending = saved["results"], False
  else:
    results, pending = _quiz_feedback(saved["englishResults"], language)
    if not pending:
      assessment_feedback.update_one({**key, "results": {"$exists": False}}, {"$set": {"results": results}})
      results = assessment_feedback.find_one(key)["results"]
  return jsonify({"results": results, "replyLanguage": language, "translationPending": pending}), 200


def _apply_quiz_score(user: dict, attempt: dict):
  """Credit the attempt and advance the score together in the learner record."""
  quiz = attempt["quiz"]
  subtopic = attempt["key"]["subtopic"]
  context = attempt["levelContext"] or ""
  attempt_id = attempt["_id"]
  receipt = f"appliedQuizAttempts.{attempt_id}"
  delta = _score_delta_from_quiz_percent(round(quiz["score"] * 10, 2))
  user_key = {"_id": user["_id"]}
  for _ in range(8):
    if user is None:
      break
    applied = user.get("appliedQuizAttempts", {}).get(attempt_id)
    if applied is not None:
      return applied, user, False
    version = user.get("quizScoreVersion", 0) + 1
    score = max(20.0, min(100.0, round(float(user.get("personalizationScore", 40)) + delta, 2)))
    level, targets, changed = _next_level_with_stability(
      current_level=_normalize_level(user.get("level")),
      target_level=_target_level_for_score(score),
      recent_targets=user["recentLevelTargets"] if isinstance(user.get("recentLevelTargets"), list) else [],
    )
    updated = users.find_one_and_update(
      {**user_key, "quizScoreVersion": user.get("quizScoreVersion", {"$exists": False}),
       receipt: {"$exists": False}},
      {"$set": {
        receipt: version,
        "quizScoreVersion": version,
        "lastTopicJudgeSummary": context[:500],
        "lastTopicRecap": ("Previous quiz completed. " + context)[:300],
        "lastQuizContextInEnglish": True,
        "lastSubTopicStudied": subtopic,
        "currentTopic": subtopic,
        "personalizationScore": score,
        "level": level,
        "recentLevelTargets": targets,
      }},
      return_document=ReturnDocument.AFTER,
    )
    if updated:
      return version, updated, changed
    user = users.find_one(user_key)
  return None


def _save_quiz_progress(attempt: dict, version: int) -> dict:
  key, quiz = attempt["key"], attempt["quiz"]
  user_subtopics.update_one(key, {"$setOnInsert": {
    "createdAt": quiz["submittedAt"], "contentGenerated": False, "content": "",
  }}, upsert=True)
  # Replaying an earlier submission can repair a missing write without replacing a newer quiz.
  fields = {"quiz": {**quiz, "scoreVersion": version}, "studied": True}
  if attempt["topic"]:
    fields["topic"] = attempt["topic"]
  user_subtopics.update_one({
    **key, "$or": [{"quiz.scoreVersion": {"$exists": False}}, {"quiz.scoreVersion": {"$lt": version}}],
  }, {"$set": fields, "$max": {"lastViewedAt": quiz["submittedAt"]}})
  stored = user_subtopics.find_one({**key, "quiz.id": quiz["id"]}, {"quiz": 1})
  return stored["quiz"] if stored else quiz


@app.route("/api/quiz/submit", methods=["POST"])
@learner_required
def quiz_submit(user):
  body = request.get_json(silent=True) or {}
  subtopic_name = (body.get("subtopicName") or "").strip()
  course = (body.get("course") or "").strip()
  questions = body.get("questions")
  user_answers = body.get("userAnswers")
  attempt_id = body.get("attemptId")
  if attempt_id is not None and (not isinstance(attempt_id, str)
                                 or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", attempt_id)):
    return jsonify({"error": "Invalid attemptId."}), 400

  if not subtopic_name:
    return jsonify({"error": "subtopicName is required."}), 400
  if course not in VALID_COURSES:
    return jsonify({"error": "Valid course is required."}), 400
  if (not isinstance(questions, list) or not all(isinstance(q, dict) for q in questions)
      or not isinstance(user_answers, list) or len(questions) != len(user_answers)
      or not all(isinstance(answer, str) for answer in user_answers)):
    return jsonify({"error": "Each question must have a corresponding text answer."}), 400

  items = [{
    "question": q.get("question") or q.get("Question", ""),
    "modelAnswer": q.get("answer") or q.get("Answer", ""),
    "userAnswer": answer,
    "difficulty": q.get("difficulty") or q.get("Difficulty", "Easy"),
    "knowledgeDimension": q.get("knowledgeDimension") or q.get("KnowledgeDimension", "Factual"),
  } for q, answer in zip(questions, user_answers)]
  if not _quiz_items_valid(items):
    return jsonify({"error": "Each question must have a corresponding text answer."}), 400
  resolved_user_id = user.get("userId") or user.get("email")
  key = {"userId": resolved_user_id, "course": course, "subtopic": subtopic_name}
  fingerprint = sha256(json.dumps([course, subtopic_name, items], sort_keys=True).encode()).hexdigest()
  scope = f"client:{attempt_id}" if attempt_id is not None else f"legacy:{fingerprint}"
  attempt_key = {"_id": sha256(f"{user['_id']}:{scope}".encode()).hexdigest()}
  attempt = quiz_attempts.find_one(attempt_key)
  if attempt is None:
    try:
      english_items, judge_results, level_context, _ = _judge_english_quiz(items, from_catalog=True)
    except LanguageLayerError:
      return jsonify({"error": "Answer language processing is temporarily unavailable. Try again."}), 503
    score = round(sum(int(r.get("marks", 0)) for r in judge_results) / len(judge_results), 2)
    saved = {
      "key": key,
      "topic": (body.get("topic") or "").strip(),
      "fingerprint": fingerprint,
      "levelContext": level_context,
      "quiz": {
        "id": attempt_key["_id"],
        "questions": questions,
        "userAnswers": user_answers,
        "englishItems": english_items,
        "englishJudgeResults": judge_results,
        "score": score,
        "submittedAt": datetime.now(UTC),
      },
    }
    try:
      attempt = quiz_attempts.find_one_and_update(
        attempt_key, {"$setOnInsert": saved}, upsert=True, return_document=ReturnDocument.AFTER,
      )
    except DuplicateKeyError:
      attempt = quiz_attempts.find_one(attempt_key)
  if attempt["fingerprint"] != fingerprint:
    return jsonify({"error": "This attempt ID already belongs to a different submission."}), 409
  progress = _apply_quiz_score(user, attempt)
  if progress is None:
    return jsonify({"error": "Could not save quiz progress. Please retry the submission."}), 503
  version, updated, level_changed = progress
  quiz = _save_quiz_progress(attempt, version)
  score = quiz["score"]
  quiz_percent = round(score * 10, 2)
  language = _learner_language(user)
  return jsonify({
    "message": "Quiz submitted successfully.",
    **_saved_quiz_feedback(key, quiz, language, retranslate=True),
    "score": score,
    "quizPercent": quiz_percent,
    "scoreDelta": _score_delta_from_quiz_percent(quiz_percent),
    "personalizationScore": updated["personalizationScore"],
    "level": updated["level"],
    "levelChanged": level_changed,
  }), 201

def _saved_quiz_feedback(key: dict, quiz: dict, language: Language, *, retranslate: bool = False) -> dict:
  english_results = quiz.get("englishJudgeResults")
  results = quiz.get("judgeResults") or []
  pending = False
  if english_results and quiz.get("replyLanguage") != language:
    if retranslate:
      results, pending = _quiz_feedback(english_results, language)
      if not pending:
        user_subtopics.update_one(
          {**key, "quiz.id": quiz["id"]},
          {"$set": {"quiz.judgeResults": results, "quiz.replyLanguage": language}},
        )
    else:
      results, pending = _marks_only(english_results), True
  return {"judgeResults": results, "replyLanguage": language, "translationPending": pending}


def _quiz_summary(quiz: dict) -> dict:
  return {
    "questions": quiz.get("questions", []),
    "userAnswers": quiz.get("userAnswers", []),
    "score": quiz.get("score"),
    "submittedAt": quiz.get("submittedAt").isoformat() if quiz.get("submittedAt") else None,
  }


@app.route("/api/quiz/status", methods=["POST"])
@learner_required
def quiz_status(user):
  body = request.get_json(silent=True) or {}
  subtopic_name = (body.get("subtopicName") or "").strip()
  course = (body.get("course") or "").strip()
  if not subtopic_name or course not in VALID_COURSES:
    return jsonify({"error": "A valid course and subtopic are required."}), 400

  key = {"userId": user.get("userId") or user.get("email"), "course": course, "subtopic": subtopic_name}
  record = user_subtopics.find_one(key, {"quiz": 1})
  quiz = (record or {}).get("quiz")
  if not isinstance(quiz, dict) or not quiz:
    return jsonify({"attempted": False}), 200
  return jsonify({"attempted": True, "submission": {
    **_quiz_summary(quiz),
    **_saved_quiz_feedback(key, quiz, _learner_language(user), retranslate=body.get("localize") is True),
  }}), 200


def _lesson_body(content: str) -> str:
  for heading, *_ in _REFERENCE_COPY.values():
    content = content.split(f"### {heading}", 1)[0]
  return content.strip()


def _lesson_display(doc: dict, language: Language, *, cached: bool) -> dict:
  resources = doc.get("recommendedResources") or []
  stored_display = doc.get("content") or ""
  already_localized = _lesson_body(stored_display) and reply_language(_effective_stored_content_language(doc)) == language
  display = stored_display if already_localized else ""
  english = (doc.get("englishContent") or "").strip()
  if not display and english:
    try:
      display = _append_reference_resource_section(localize_reply(english, language), resources, language)
    except LanguageLayerError as exc:
      print(f"[Personalize] Translation pending: {exc}")
    else:
      user_subtopics.update_one(
        {"_id": doc["_id"], "englishContent": doc["englishContent"]},
        {"$set": {"content": display, "contentLanguage": language}},
      )
  return {
    "content": display,
    "recommendedResources": resources,
    "studied": bool(doc.get("studied")),
    "contentGenerated": bool(display),
    "cached": cached,
    "replyLanguage": language,
    "translationPending": not display,
    "personalizationFallback": bool(doc.get("personalizationFallback")),
  }


def _save_english_lesson(key: dict, topic: str, content: str, resources: list[dict], fallback: bool) -> dict:
  now = datetime.now(UTC)
  missing_english = {**key, "englishContent": {"$in": [None, ""]}}
  fields = {
    "englishContent": content,
    "contentGenerated": True,
    "recommendedResources": resources,
    "personalizationFallback": fallback,
    "lastViewedAt": now,
  }
  try:
    user_subtopics.update_one(
      missing_english,
      {"$set": fields, "$setOnInsert": {"createdAt": now, "quiz": {}, "studied": False, "topic": topic}},
      upsert=True,
    )
  except DuplicateKeyError:
    # A progress write or another request may have inserted the lesson.
    user_subtopics.update_one(missing_english, {"$set": fields})
  return user_subtopics.find_one(key)


def _previous_lesson_context(user: dict, course: str) -> tuple[str, str]:
  feedback = user.get("lastTopicJudgeSummary") or ""
  recap = user.get("lastTopicRecap") or ""
  if feedback or recap:
    # Earlier records can predate English quiz grading.
    if not user.get("lastQuizContextInEnglish"):
      try:
        feedback, recap = [item.english_text if item else "" for item in normalize_inputs([feedback, recap])]
      except LanguageLayerError:
        feedback, recap = "", ""

  previous = user.get("lastSubTopicStudied")
  if previous:
    record = user_subtopics.find_one({
      "userId": user.get("userId") or user.get("email"), "course": course, "subtopic": previous,
    }, {"quiz": 1})
    saved_quiz = (record or {}).get("quiz")
    quiz = saved_quiz if isinstance(saved_quiz, dict) else {}
    items = quiz.get("englishItems", [])
    if quiz and not items:
      legacy_items = [
        ((question.get("question") or question.get("Question") or "")[:200], answer[:250])
        for question, answer in zip(quiz.get("questions", [])[:5], quiz.get("userAnswers", [])[:5])
        if isinstance(question, dict) and isinstance(answer, str) and answer.strip()
      ]
      if legacy_items:
        try:
          text = normalize_inputs([part for pair in legacy_items for part in pair])
          items = [{"question": q.english_text if q else "", "userAnswer": a.english_text}
                   for q, a in zip(text[::2], text[1::2]) if a]
        except LanguageLayerError:
          pass
    if items:
      answers = "\n".join(f"{i}. {item['question'][:200]}\n   Learner answer: {item['userAnswer'][:250]}"
                          for i, item in enumerate(items[:5], 1) if item["userAnswer"].strip())
      if answers:
        feedback = (feedback + "\n\nPrevious quiz answers:\n" + answers).strip()
  return feedback, recap


@app.route("/api/personalize/content", methods=["POST"])
@learner_required
def personalize_content(user):
  """Generate English course material once, then deliver it in the learner's language."""
  body = request.get_json(silent=True) or {}
  subtopic_name = (body.get("subtopicName") or "").strip()
  course = (body.get("course") or "").strip()
  if not subtopic_name:
    return jsonify({"error": "subtopicName is required."}), 400
  if course not in VALID_COURSES:
    return jsonify({"error": "Valid course is required."}), 400
  key = {"userId": user.get("userId") or user.get("email"), "course": course, "subtopic": subtopic_name}
  language = _learner_language(user)
  existing = user_subtopics.find_one(key) or {}
  legacy_body = _lesson_body(existing.get("content") or "")
  if existing.get("englishContent") or (
    existing.get("contentGenerated") and legacy_body
    and reply_language(_effective_stored_content_language(existing)) == language
  ):
    return jsonify(_lesson_display(existing, language, cached=True)), 200

  if existing.get("contentGenerated") and legacy_body:
    stored_language = reply_language(_effective_stored_content_language(existing))
    try:
      english = legacy_body if stored_language == "english" else normalize_input(legacy_body).english_text
    except LanguageLayerError:
      if not body.get("baseContent"):
        return jsonify(_lesson_display(existing, language, cached=True)), 200
    else:
      saved = _save_english_lesson(key, body.get("topic") or "", english,
                                  existing.get("recommendedResources") or [], bool(existing.get("personalizationFallback")))
      return jsonify(_lesson_display(saved, language, cached=True)), 200

  base_content = body.get("baseContent")
  if not isinstance(base_content, str) or not base_content.strip():
    return jsonify({"error": "baseContent is required when content is not already stored."}), 400
  context_overrides = [body.get("previousQuizFeedback", ""), body.get("lastTopicRecap", "")]
  if not all(isinstance(value, str) for value in context_overrides):
    return jsonify({"error": "Quiz feedback and topic recap must be text."}), 400

  # The course catalogs supply English material. Localized imports must cross the same boundary.
  try:
    english_topic = normalize_input(subtopic_name).english_text if has_arabic_letters(subtopic_name) else subtopic_name
    if has_arabic_letters(base_content):
      base_content = normalize_input(base_content).english_text
    feedback, recap = _previous_lesson_context(user, course)
    if any(context_overrides):
      overrides = normalize_inputs(context_overrides)
      feedback = overrides[0].english_text if overrides[0] else feedback
      recap = overrides[1].english_text if overrides[1] else recap
  except LanguageLayerError:
    return jsonify({"error": "Lesson language processing is temporarily unavailable. Try again."}), 503

  level = _normalize_level(user.get("level"))
  # Unified Local Pedagogical Engine: LlamaIndex Hybrid + BGE-M3 Reranker + LangMem + Local Gemma 4 12B
  content = ""
  recommended_resources: list[dict] = []
  track_map = {"Course 1": "tevta_3m", "Course 2": "tevta_6m", "Course 3": "tevta_1yr"}
  try:
    result = get_pedagogical_workflow()["graph"].invoke({
      "learner_id": learner_key(user),
      "student_id": learner_key(user),
      "topic": english_topic,
      "query": "",
      "english_query": english_topic,
      "requested_mode": "interactive_lesson",
      "course_track": track_map.get(course, "auto"),
      "skill_level": {"easy": "Beginner", "intermediate": "Intermediate", "advanced": "Advanced"}[level],
      "strengths": user.get("strengths") or ["General electrical principles"],
      "weaknesses": [feedback] if feedback else [],
      "preferred_language": "english",
      "prior_context": recap,
      "base_content": base_content,
      "include_resources": True,
      "allow_resources": True,
    })
    content = (result.get("response") or result.get("lesson_plan") or "").strip()
    recommended_resources = result.get("recommended_resources") or []
  except Exception as exc:
    print(f"[Personalize] Unified Pedagogical Agent unavailable ({type(exc).__name__}): {exc}")

  used_fallback = not content.strip()
  if used_fallback:
    content = _local_personalize_content(english_topic, base_content, level, feedback, recap)

  resources = _merge_resources(
    recommended_resources,
    _resources_from_text_urls(content, top_k=5),
    _resources_from_text_urls(base_content, top_k=5),
    top_k=5,
  )
  saved = _save_english_lesson(key, body.get("topic") or "", content, resources, used_fallback)
  users.update_one({"_id": user["_id"]}, {"$set": {"currentTopic": subtopic_name}})
  return jsonify(_lesson_display(saved, language, cached=False)), 200


@app.route("/api/sparky/sessions", methods=["GET"])
@learner_required
def sparky_list_sessions(user):
  return jsonify(sessions=session_summaries(
    sparky_turns, sparky_sessions, learner_key(user), user.get("userId") or user.get("email"),
  ))


@app.route("/api/sparky/session", methods=["GET"])
@learner_required
def sparky_get_session(user):
  date_key = _sanitize_date_key(request.args.get("dateKey", ""))
  if not date_key:
    return jsonify({"error": "Valid dateKey (YYYY-MM-DD) is required."}), 400
  return jsonify(dateKey=date_key, messages=day_messages(
    sparky_turns, sparky_sessions, learner_key(user), user.get("userId") or user.get("email"), date_key,
  ))


@app.route("/api/sparky/chat", methods=["POST"])
@learner_required
def sparky_chat(user):
  body = request.get_json(silent=True)
  if not isinstance(body, dict):
    return jsonify({"error": "A JSON request body is required."}), 400
  message = body.get("message")
  if not isinstance(message, str) or not message.strip():
    return jsonify({"error": "message is required."}), 400
  if len(message) > 12000:
    return jsonify({"error": "Message is too long."}), 400
  date = body.get("dateKey")
  date_key = _sanitize_date_key(date) if isinstance(date, str) else None
  if not date_key:
    return jsonify({"error": "Valid dateKey (YYYY-MM-DD) is required."}), 400
  turn_id = body.get("turnId", uuid4().hex)
  if not isinstance(turn_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", turn_id):
    return jsonify({"error": "Invalid turnId."}), 400

  learner_id = learner_key(user)
  legacy_id = user.get("userId") or user.get("email")
  turn_key = f"{learner_id}:{turn_id}"
  turn = sparky_turns.find_one({"_id": turn_key})
  if turn is None:
    history = english_day_context(sparky_turns, sparky_sessions, learner_id, legacy_id, date_key)
    level = {"easy": "Beginner", "intermediate": "Intermediate", "advanced": "Advanced"}[_normalize_level(user.get("level"))]
    user_course = (user.get("course") or user.get("courseEnrolled") or "").strip()
    track_map = {"Course 1": "tevta_3m", "Course 2": "tevta_6m", "Course 3": "tevta_1yr"}
    try:
      result = get_pedagogical_workflow()["graph"].invoke({
        "learner_id": learner_id,
        "student_id": learner_id,
        "query": message,
        "topic": str(user.get("currentTopic") or ""),
        "course_track": track_map.get(user_course, "auto"),
        "skill_level": level,
        "preferred_language": _learner_language(user),
        "is_follow_up": bool(history.strip()),
        "prior_context": history,
        "strengths": user.get("strengths") or [],
        "weaknesses": [str(user["lastTopicJudgeSummary"])]
                      if user.get("lastTopicJudgeSummary") else [],
        "include_resources": True,
      })
      native_reply = (result.get("response") or "").strip()
      if not native_reply:
        raise RuntimeError("Empty tutor reply")
    except Exception as e:
      _mark_llm_unavailable(e)
      return jsonify({"error": "Ustaad is busy or unavailable. Please try again shortly.", "code": "tutor_unavailable"}), 503

    now = datetime.now(UTC)
    target = result.get("reply_language") or "english"
    src_lang = result.get("source_language") or "english"
    # Direct single-call native EN/Urdu/Roman Urdu reply; TutorArchive normalizes to English in background for LangMem.
    turn = {
      "_id": turn_key, "turnId": turn_id, "learnerId": learner_id, "dateKey": date_key,
      "createdAt": now, "question": message, "reply": native_reply,
      "englishQuery": message if src_lang == "english" else None,
      "englishReply": native_reply if target == "english" else None,
      "sourceLanguage": src_lang,
      "replyLanguage": target, "languagePreferenceUpdate": result.get("standing_reply_language") or "unchanged",
      "resources": result.get("recommended_resources", []),
      "contextStatus": {"memory": result.get("memory_status"), "resources": result.get("resource_status"),
                        "curriculum": result.get("curriculum_status")},
      "memory": {"status": "pending", "nextAttemptAt": now, "attempts": 0},
    }
    try:
      sparky_turns.insert_one(turn)
    except DuplicateKeyError:
      turn = sparky_turns.find_one({"_id": turn_key})

  if turn["dateKey"] != date_key or turn["question"] != message:
    return jsonify({"error": "This turn ID already belongs to another exchange."}), 409
  if turn.get("languagePreferenceUpdate") in {"english", "urdu", "roman_urdu"}:
    _save_language_preference(user, turn["languagePreferenceUpdate"], turn["createdAt"])
  return _sparky_reply_response(_localize_sparky_turn(turn), learner_id, legacy_id)


def _localize_sparky_turn(turn):
  if turn.get("reply") is not None:
    return turn
  try:
    reply = localize_reply(turn["englishReply"], reply_language(turn["replyLanguage"]))
  except LanguageLayerError as exc:
    print(f"[Sparky] Reply translation pending ({type(exc).__name__})")
  else:
    sparky_turns.update_one({"_id": turn["_id"], "reply": None}, {"$set": {
      "reply": reply, "memory.status": "pending", "memory.nextAttemptAt": datetime.now(UTC),
    }})
  return sparky_turns.find_one({"_id": turn["_id"]})


def _sparky_reply_response(turn, learner_id, legacy_id):
  if turn.get("reply") is not None:
    tutor_archive.notify()
  return jsonify(reply=without_evidence_labels(turn.get("reply")), dateKey=turn["dateKey"], sparkyFallback=False,
                 messages=day_messages(sparky_turns, sparky_sessions, learner_id, legacy_id, turn["dateKey"]))


@app.route("/api/sparky/chat/<turn_id>/localize", methods=["POST"])
@learner_required
def sparky_retry_localization(user, turn_id):
  learner_id = learner_key(user)
  turn = sparky_turns.find_one({"_id": f"{learner_id}:{turn_id}"})
  if not turn:
    return jsonify({"error": "Exchange not found."}), 404
  return _sparky_reply_response(_localize_sparky_turn(turn), learner_id, user.get("userId") or user.get("email"))


@app.route("/api/assessment/random-questions", methods=["POST"])
@learner_required
def assessment_random_questions(user):
  course = (user.get("course") or user.get("courseEnrolled") or "").strip()
  if course not in VALID_COURSES:
    return jsonify({"error": "You must enroll in Course 1, 2, or 3 before using automated assessment."}), 403

  level_key = _normalize_level(user.get("level"))
  pairs = _load_all_assessment_pairs(course)
  if not pairs:
    return jsonify({"error": "No assessment questions are available for this course yet."}), 404

  picked = _shuffle_assessment_by_level(pairs, level_key)
  out_q = []
  for p in picked:
    out_q.append(
      {
        "question": p.get("question", ""),
        "modelAnswer": p.get("modelAnswer", ""),
        "difficulty": p.get("difficulty", "Easy"),
        "knowledgeDimension": p.get("knowledgeDimension", "Factual"),
        "sourceUrl": p.get("sourceUrl", ""),
      }
    )
  return jsonify({"course": course, "level": level_key, "questions": out_q}), 200


@app.route("/api/subtopic/<path:subtopic_id>", methods=["GET"])
@learner_required
def get_subtopic(user, subtopic_id: str):
  """Fetch the signed-in learner's stored subtopic for the requested course."""
  course = (request.args.get("course") or "").strip()
  subtopic = subtopic_id.strip()

  if not course or course not in VALID_COURSES:
    return jsonify({"error": "Valid course is required."}), 400
  if not subtopic:
    return jsonify({"error": "subtopic id is required."}), 400

  resolved_user_id = user.get("userId") or user.get("email")
  doc = user_subtopics.find_one({"userId": resolved_user_id, "course": course, "subtopic": subtopic})
  if not doc:
    return jsonify({"error": "Subtopic not found."}), 404

  quiz = doc.get("quiz") if isinstance(doc.get("quiz"), dict) else {}
  language = _learner_language(user)
  _maybe_backfill_content_language(doc)
  matches_preference = reply_language(_effective_stored_content_language(doc)) == language
  stored_content = doc.get("content") or ""
  raw_content = stored_content if matches_preference and _lesson_body(stored_content) else ""

  out = {
    "userId": doc.get("userId"),
    "course": doc.get("course"),
    "topic": doc.get("topic", ""),
    "subtopic": doc.get("subtopic"),
    "studied": bool(doc.get("studied")),
    "contentGenerated": bool(raw_content) and bool(doc.get("contentGenerated")),
    "translationPending": bool(doc.get("englishContent")) and not raw_content,
    "replyLanguage": language,
    "content": raw_content,
    "quiz": {**_quiz_summary(quiz), **_saved_quiz_feedback({"_id": doc["_id"]}, quiz, language)},
    "createdAt": doc.get("createdAt").isoformat() if doc.get("createdAt") else None,
    "lastViewedAt": doc.get("lastViewedAt").isoformat() if doc.get("lastViewedAt") else None,
  }
  return jsonify(out), 200

def _legacy_subtopic_key(doc: dict) -> dict | None:
  uid = (doc.get("userId") or "").strip()
  email = normalize_email(doc.get("email") or "")
  if not uid and email:
    user = users.find_one({"email": email}, {"userId": 1}) or {}
    uid = user.get("userId") or email
  course = (doc.get("course") or "").strip()
  subtopic = (doc.get("subtopicName") or "").strip()
  if uid and course and subtopic:
    return {"userId": uid, "course": course, "subtopic": subtopic}
  return None


@app.cli.command("migrate-user-subtopics")
def migrate_user_subtopics():
  """Copy missing legacy lesson and quiz fields into the learner's progress."""
  now = datetime.now(UTC)
  migrated_content = migrated_quiz = 0
  for doc in personalized_content.find({}).sort("createdAt", -1):
    key = _legacy_subtopic_key(doc)
    content = doc.get("content")
    if not key or not isinstance(content, str) or not content.strip():
      continue
    user_subtopics.update_one(key, {"$setOnInsert": {
      "topic": "", "studied": False, "quiz": {}, "createdAt": doc.get("createdAt") or now,
    }}, upsert=True)
    fields = {"content": content, "contentGenerated": True}
    if doc.get("contentLanguage"):
      fields["contentLanguage"] = doc["contentLanguage"]
    result = user_subtopics.update_one({
      **key, "content": {"$in": [None, ""]}, "englishContent": {"$in": [None, ""]},
    }, {"$set": fields})
    migrated_content += result.modified_count

  for doc in quiz_submissions.find({}).sort("submittedAt", -1):
    key = _legacy_subtopic_key(doc)
    questions = doc.get("questions") or []
    if not key or not questions:
      continue
    results = doc.get("judgeResults") or []
    marks = [row["marks"] for row in results if isinstance(row, dict) and isinstance(row.get("marks"), (int, float))]
    user_subtopics.update_one(key, {"$setOnInsert": {
      "topic": "", "contentGenerated": False, "content": "", "createdAt": now,
    }}, upsert=True)
    result = user_subtopics.update_one({**key, "quiz": {"$in": [None, {}]}}, {"$set": {
      "studied": True,
      "quiz": {
        "questions": questions,
        "userAnswers": doc.get("userAnswers", []),
        "judgeResults": results,
        "score": round(sum(marks) / len(marks), 2) if marks else None,
        "submittedAt": doc.get("submittedAt") or now,
      },
    }})
    migrated_quiz += result.modified_count

  print(f"Migrated {migrated_content} lessons and {migrated_quiz} quizzes.")

# =====================================================================
# MODULE 2: PEDAGOGICAL REASONING AGENT (LANGGRAPH + LLAMAINDEX + GEMMA 4 12B)
# Lead: Muhammad Abdullah Waqar
# =====================================================================
_langgraph_instance = None
_bloom_qa_cache = None


def get_pedagogical_workflow():
    global _langgraph_instance
    if _langgraph_instance is None:
        from pedagogical_langgraph import (
            MODEL_NAME,
            LLAMA_CPP_BASE_URL,
            OLLAMA_BASE_URL,
            get_rag,
            pedagogical_graph,
        )
        _langgraph_instance = {
            "graph": pedagogical_graph,
            "rag": get_rag(),
            "get_rag": get_rag,
            "model_name": MODEL_NAME,
            "inference_url": LLAMA_CPP_BASE_URL,
            "ollama_url": OLLAMA_BASE_URL,
        }
    return _langgraph_instance


def _load_held_out_bloom_qas() -> list[dict]:
    """Load strictly held-out 07_Senior_Bloom_QA.json for live micro-quizzes (never indexed in RAG)."""
    global _bloom_qa_cache
    if _bloom_qa_cache is not None:
        return _bloom_qa_cache
    fyp_root = Path(os.getenv("FYP_ROOT", str(_BACKEND_DIR.parents[3])))
    p = fyp_root / "Datasets" / "Cleaned_Dataset_FYP" / "07_Senior_Bloom_QA.json"
    if p.is_file():
        try:
            with p.open("r", encoding="utf-8") as f:
                _bloom_qa_cache = json.load(f)
        except Exception as exc:
            print(f"[QuickQuiz] Failed loading {p}: {exc}")
            _bloom_qa_cache = []
    else:
        _bloom_qa_cache = []
    return _bloom_qa_cache


@app.route("/api/pedagogical/status", methods=["GET"])
def pedagogical_status():
    try:
        from llm_client import verify_gemma_12b_available
        wf = get_pedagogical_workflow()
        rag = wf["rag"]
        llm_info = verify_gemma_12b_available(wf["model_name"], wf["ollama_url"])
        return jsonify({
            "status": "online" if llm_info.get("installed") else "model_missing",
            "orchestrator": "LangGraph Conditional StateGraph + LlamaIndex Parent-Child + BGE-M3 Reranker + LangMem",
            "model": llm_info.get("model") or wf["model_name"],
            "inference_engine": llm_info.get("backend", "local"),
            "inference_url": wf["inference_url"],
            "gateway_online": llm_info.get("gateway_online", False),
            "ollama_online": llm_info.get("ollama_online", False),
            "model_installed": llm_info.get("installed", False),
            "ollama_url": wf["ollama_url"],
            "memory_configured": memory_configured(),
            "rag_document_count": rag.count(),
            "rag_parent_count": rag.parent_count(),
            "rag_collection": rag.collection_name,
            "embed_model": rag.embed_model_name,
            "rerank_model": rag.rerank_model_name,
            "purely_dynamic": True,
        }), 200
    except Exception as e:
        return jsonify({"status": "error", "error": str(e)}), 500


@app.route("/api/pedagogical/lesson-plan", methods=["POST"])
def pedagogical_lesson_plan():
    """Generate a purely dynamic, curriculum-grounded interactive lesson or study plan."""
    data = request.get_json(silent=True) or {}
    topic = (data.get("topic") or "").strip()
    if not topic:
        return jsonify({"error": "topic is required"}), 400
    profile = data.get("student_profile") or {}
    requested_mode = (data.get("mode") or "interactive_lesson").strip().lower()
    course_track = (data.get("course_track") or profile.get("courseTrack") or "auto").strip().lower()

    state_input = {
        "student_id": profile.get("studentId", "stu_guest"),
        "topic": topic,
        "query": (data.get("query") or "").strip(),
        "requested_mode": requested_mode,
        "course_track": course_track,
        "skill_level": profile.get("skillLevel") or data.get("skill_level") or "Beginner",
        "strengths": profile.get("strengths") or data.get("strengths") or [],
        "weaknesses": profile.get("weaknesses") or data.get("weaknesses") or [],
        "preferred_language": profile.get("preferredLanguage") or data.get("preferred_language") or "roman_urdu",
        "is_follow_up": False,
        "prior_context": "",
        "include_resources": bool(data.get("include_resources", True)),
    }
    try:
        wf = get_pedagogical_workflow()
        result = wf["graph"].invoke(state_input)
        text = result.get("response") or result.get("lesson_plan") or ""
        return jsonify({
            "topic": topic,
            "skill_level": result.get("skill_level"),
            "language": result.get("preferred_language"),
            "reply_language": result.get("reply_language"),
            "course_track": result.get("course_track"),
            "intent": result.get("intent"),
            "topic_type": result.get("topic_type"),
            "taxonomy_subtopic": result.get("taxonomy_subtopic"),
            "evidence_sufficient": result.get("evidence_sufficient", True),
            "refused": not bool(result.get("evidence_sufficient", True)),
            "max_rerank_score": result.get("max_rerank_score", 0.0),
            "memory_status": result.get("memory_status"),
            "resource_status": result.get("resource_status"),
            "response": text,
            "lesson_plan": text,
            "retrieved_sources": result.get("retrieved_sources", []),
            "recommended_resources": result.get("recommended_resources", []),
            "telemetry": result.get("telemetry", {}),
            "status": result.get("status"),
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/pedagogical/explain", methods=["POST"])
def pedagogical_explain():
    """Dynamic explanation, guided workshop diagnosis, study plan, or follow-up Q&A."""
    data = request.get_json(silent=True) or {}
    query = (data.get("query") or "").strip()
    if not query:
        return jsonify({"error": "query is required"}), 400
    profile = data.get("student_profile") or {}
    course_track = (data.get("course_track") or profile.get("courseTrack") or "auto").strip().lower()

    state_input = {
        "student_id": profile.get("studentId", "stu_guest"),
        "query": query,
        "topic": (data.get("topic") or "").strip(),
        "requested_mode": (data.get("mode") or "").strip().lower(),
        "course_track": course_track,
        "skill_level": profile.get("skillLevel") or data.get("skill_level") or "Beginner",
        "strengths": profile.get("strengths") or data.get("strengths") or [],
        "weaknesses": profile.get("weaknesses") or data.get("weaknesses") or [],
        "preferred_language": profile.get("preferredLanguage") or data.get("preferred_language") or "roman_urdu",
        "is_follow_up": bool(data.get("is_follow_up")),
        "prior_context": (data.get("prior_context") or "")[:3000],
        "include_resources": bool(data.get("include_resources", not bool(data.get("is_follow_up")))),
    }
    try:
        wf = get_pedagogical_workflow()
        result = wf["graph"].invoke(state_input)
        response_text = result.get("response") or result.get("lesson_plan") or ""
        return jsonify({
            "query": query,
            "skill_level": result.get("skill_level"),
            "language": result.get("preferred_language"),
            "reply_language": result.get("reply_language"),
            "course_track": result.get("course_track"),
            "memory_status": result.get("memory_status"),
            "resource_status": result.get("resource_status"),
            "intent": result.get("intent"),
            "topic_type": result.get("topic_type"),
            "taxonomy_subtopic": result.get("taxonomy_subtopic"),
            "evidence_sufficient": result.get("evidence_sufficient", True),
            "refused": not bool(result.get("evidence_sufficient", True)),
            "max_rerank_score": result.get("max_rerank_score", 0.0),
            "response": response_text,
            "retrieved_sources": result.get("retrieved_sources", []),
            "recommended_resources": result.get("recommended_resources", []),
            "telemetry": result.get("telemetry", {}),
            "status": result.get("status"),
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/pedagogical/quick-quiz", methods=["POST"])
def pedagogical_quick_quiz():
    """Return 3 Bloom-graded self-check questions from the held-out 07_Senior_Bloom_QA bank."""
    data = request.get_json(silent=True) or {}
    topic = (data.get("topic") or "").strip().lower()
    skill = (data.get("skill_level") or "Beginner").strip().lower()
    diff_target = "easy" if skill in ("beginner", "easy") else ("hard" if skill in ("advanced", "hard") else "intermediate")

    pool = _load_held_out_bloom_qas()
    if not pool:
        return jsonify({"questions": []}), 200

    keywords = [w for w in re.findall(r"[a-z0-9]{3,}", topic) if w not in {"the", "and", "for", "with", "how", "car", "vehicle"}]
    scored = []
    for item in pool:
        if (item.get("difficulty") or "").lower() != diff_target:
            continue
        hay = f"{item.get('topic','')} {item.get('question','')}".lower()
        hits = sum(1 for k in keywords if k in hay)
        if hits > 0:
            scored.append((hits, item))
    scored.sort(key=lambda x: x[0], reverse=True)
    top_pool = [it for _, it in scored[:25]]
    random.shuffle(top_pool)
    picked = top_pool[:3]
    return jsonify({
        "topic": topic,
        "difficulty": diff_target,
        "questions": [
            {
                "question": q.get("question", ""),
                "answer": q.get("answer", ""),
                "difficulty": q.get("difficulty", diff_target),
                "knowledge_dimension": q.get("knowledge_dimension") or "Conceptual",
                "topic": q.get("topic", ""),
            }
            for q in picked
        ],
    }), 200


if __name__ == "__main__":
  port = int(os.getenv("PORT", "5000"))
  tutor_archive.notify()
  app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)
