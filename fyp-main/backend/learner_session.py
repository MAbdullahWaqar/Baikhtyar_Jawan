"""Bind learner data to an account that has signed in to the local application."""

import os
import secrets

from bson import ObjectId
from flask import request
from itsdangerous import BadData, URLSafeTimedSerializer


_session_tokens = URLSafeTimedSerializer(
    os.getenv("BJ_SESSION_SECRET") or secrets.token_urlsafe(32),
    salt="baikhtyar-learner-session",
)
_SESSION_MAX_AGE = 7 * 24 * 60 * 60


def issue_session(user):
    return _session_tokens.dumps(str(user["_id"]))


def signed_in_user(users):
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    try:
        account_id = _session_tokens.loads(token, max_age=_SESSION_MAX_AGE)
    except BadData:
        return None
    if not isinstance(account_id, str) or not ObjectId.is_valid(account_id):
        return None
    return users.find_one({"_id": ObjectId(account_id)})


def learner_key(user):
    return f"account_{user['_id']}"
