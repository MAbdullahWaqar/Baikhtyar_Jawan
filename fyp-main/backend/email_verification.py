"""One-time email verification links. Delivery uses SMTP when configured, otherwise the link is logged."""

import os
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from hashlib import sha256

UTC = timezone.utc
TOKEN_LIFETIME = timedelta(hours=24)


def new_token() -> tuple[str, str, datetime]:
    """(token to put in the link, hash to store, expiry). Only the hash is kept in the database."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw), datetime.now(UTC) + TOKEN_LIFETIME


def hash_token(raw: str) -> str:
    return sha256(raw.encode("utf-8")).hexdigest()


def frontend_base_url() -> str:
    configured = os.getenv("FRONTEND_URL") or (os.getenv("CORS_ORIGIN", "http://localhost:3000").split(",")[0])
    return configured.strip().rstrip("/")


def verification_link(raw_token: str) -> str:
    return f"{frontend_base_url()}/verify-email?token={raw_token}"


def smtp_configured() -> bool:
    return bool(os.getenv("SMTP_HOST") and os.getenv("SMTP_FROM"))


def send_verification_email(to_address: str, link: str) -> bool:
    """True if an email was handed to the mail server. Without SMTP settings the link is only logged."""
    if not smtp_configured():
        print(f"[Mail] SMTP is not configured. Verification link for {to_address}: {link}", flush=True)
        return False
    message = EmailMessage()
    message["Subject"] = "Verify your AutoMaahir email"
    message["From"] = os.environ["SMTP_FROM"]
    message["To"] = to_address
    message.set_content(
        "Welcome to AutoMaahir.\n\nConfirm your email address by opening this link "
        f"(it works for 24 hours):\n\n{link}\n\nIf you did not create an account, ignore this email."
    )
    try:
        with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=15) as server:
            server.starttls()
            if os.getenv("SMTP_USER"):
                server.login(os.environ["SMTP_USER"], os.getenv("SMTP_PASSWORD", ""))
            server.send_message(message)
        return True
    except (OSError, smtplib.SMTPException) as error:
        print(f"[Mail] Could not send to {to_address} ({type(error).__name__}).", flush=True)
        return False


def verification_required() -> bool:
    return os.getenv("REQUIRE_EMAIL_VERIFICATION", "").strip().lower() in {"1", "true", "yes"}
