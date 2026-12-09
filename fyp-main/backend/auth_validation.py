"""Server-side checks for account sign-up. Pure functions: no database, no Flask."""

import re
import unicodedata
from dataclasses import dataclass

PAKISTAN_CITIES = (
    "Karachi", "Lahore", "Faisalabad", "Rawalpindi", "Multan", "Hyderabad",
    "Gujranwala", "Peshawar", "Islamabad", "Quetta", "Sialkot", "Bahawalpur",
    "Sargodha", "Sukkur", "Larkana", "Sheikhupura", "Mardan", "Rahim Yar Khan",
    "Gujrat", "Kasur", "Dera Ghazi Khan", "Mingora", "Sahiwal", "Nawabshah",
    "Okara", "Mirpur Khas", "Chiniot", "Kamoke", "Sadiqabad", "Burewala",
    "Jacobabad", "Muzaffargarh", "Muridke", "Jhang", "Mandi Bahauddin",
    "Sanghar", "Chakwal", "Tando Adam Khan", "Gojra", "Bahawalnagar",
    "Pakpattan", "Daska", "Turbat", "Other",
)

NAME_MAX = 50
EMAIL_MAX = 254
EMAIL_LOCAL_MAX = 64
PASSWORD_MIN = 6
# bcrypt only reads the first 72 bytes, so a longer password would be silently cut short.
PASSWORD_MAX_BYTES = 72

_EMAIL = re.compile(r"^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$")
_PHONE_SEPARATORS = re.compile(r"[\s\-()]")


@dataclass(frozen=True)
class AuthError(Exception):
    """A failed check: a stable code for the frontend, the field it belongs to, and an English message."""

    code: str
    field: str | None
    message: str
    status: int = 400


def _text(body: dict, field: str, *, required_message: str | None = None) -> str:
    value = body.get(field)
    if value is None or (isinstance(value, str) and not value.strip()):
        raise AuthError("missing_field", field, required_message or "This field is required.")
    if not isinstance(value, str):
        raise AuthError("invalid_payload", field, "Send text for this field.")
    return value


def clean_name(value: str, field: str) -> str:
    """Letters from any script, plus spaces, dots, hyphens and apostrophes."""
    name = " ".join(value.split())
    if not name or len(name) > NAME_MAX:
        raise AuthError("invalid_name", field, f"Use 1 to {NAME_MAX} characters.")
    if not unicodedata.category(name[0]).startswith("L"):
        raise AuthError("invalid_name", field, "A name must start with a letter.")
    for char in name:
        if not (unicodedata.category(char)[0] in "LM" or char in " '.-"):
            raise AuthError("invalid_name", field, "Use letters only. Spaces, - and ' are fine.")
    return name


def clean_email(value: str) -> str:
    email = value.strip().lower()
    local = email.split("@", 1)[0]
    if len(email) > EMAIL_MAX or len(local) > EMAIL_LOCAL_MAX or not _EMAIL.fullmatch(email):
        raise AuthError("invalid_email", "email", "Enter a valid email address, like name@example.com.")
    return email


def clean_phone(value: str) -> str:
    """Digits only, then the usual Pakistani mobile forms (0300…, 92300…, +92 300…) become 0300…"""
    digits = _PHONE_SEPARATORS.sub("", value).removeprefix("+")
    if not digits.isascii() or not digits.isdigit():
        raise AuthError("invalid_phone", "phone", "Phone number must be numbers only, 10 to 13 digits.")
    if digits.startswith("0092") and len(digits) == 14:
        digits = "0" + digits[4:]
    elif digits.startswith("92") and len(digits) == 12:
        digits = "0" + digits[2:]
    elif digits.startswith("3") and len(digits) == 10:
        digits = "0" + digits
    if not 10 <= len(digits) <= 13:
        raise AuthError("invalid_phone", "phone", "Phone number must be numbers only, 10 to 13 digits.")
    return digits


def phone_variants(canonical: str) -> list[str]:
    """Other ways the same mobile number may already be stored, so duplicates are caught."""
    variants = {canonical}
    if canonical.startswith("03") and len(canonical) == 11:
        tail = canonical[1:]
        variants |= {tail, "92" + tail, "+92" + tail, "0092" + tail}
    return sorted(variants)


def clean_cnic(value: str) -> str:
    cnic = value.strip()
    if not (len(cnic) == 13 and cnic.isascii() and cnic.isdigit()):
        raise AuthError("invalid_cnic", "cnic", "CNIC must be exactly 13 digits (numbers only).")
    if len(set(cnic)) == 1 or cnic.startswith("0"):
        raise AuthError("invalid_cnic", "cnic", "Enter a real CNIC number.")
    return cnic


def check_password(password: str, *, email: str, phone: str, cnic: str) -> None:
    if not password.strip():
        raise AuthError("missing_field", "password", "This field is required.")
    if len(password) < PASSWORD_MIN:
        raise AuthError("password_too_short", "password", f"Password must be at least {PASSWORD_MIN} characters long.")
    if len(password.encode("utf-8")) > PASSWORD_MAX_BYTES:
        raise AuthError("password_too_long", "password", "Password can be at most 72 characters.")
    if password.lower() in {email, phone, cnic}:
        raise AuthError("password_guessable", "password", "Choose a password that is not your email, phone or CNIC.")


def validate_registration(body) -> dict:
    """Return the cleaned values to store, or raise AuthError for the first problem found."""
    if not isinstance(body, dict):
        raise AuthError("invalid_payload", None, "A JSON request body is required.")

    first_name = clean_name(_text(body, "firstName"), "firstName")
    last_name = clean_name(_text(body, "lastName"), "lastName")
    city = _text(body, "city").strip()
    if city not in PAKISTAN_CITIES:
        raise AuthError("invalid_city", "city", "Choose your city from the list.")
    phone = clean_phone(_text(body, "phone"))
    cnic = clean_cnic(_text(body, "cnic"))
    email = clean_email(_text(body, "email"))
    password = _text(body, "password")
    check_password(password, email=email, phone=phone, cnic=cnic)

    return {
        "firstName": first_name, "lastName": last_name, "city": city,
        "phone": phone, "cnic": cnic, "email": email, "password": password,
    }
