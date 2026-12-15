"""Reusable input validation. Raise ValueError so Pydantic turns it into a 422."""
import re

USERNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{2,29}$")
RESERVED_USERNAMES = {"admin", "administrator", "root", "support", "moderator", "system", "me"}
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_username(value: str) -> str:
    value = value.strip()
    if not USERNAME_RE.match(value):
        raise ValueError(
            "Username must be 3-30 characters, start with a letter or number, and contain "
            "only letters, numbers, underscores, dots or hyphens."
        )
    if value.lower() in RESERVED_USERNAMES:
        raise ValueError("This username is reserved.")
    return value


def validate_password(value: str) -> str:
    if len(value) < PASSWORD_MIN_LENGTH:
        raise ValueError(f"Password must be at least {PASSWORD_MIN_LENGTH} characters long.")
    if len(value) > PASSWORD_MAX_LENGTH:
        raise ValueError(f"Password is too long (maximum {PASSWORD_MAX_LENGTH} characters).")
    if not (re.search(r"[a-z]", value) and re.search(r"[A-Z]", value) and re.search(r"\d", value)):
        raise ValueError("Password must contain an uppercase letter, a lowercase letter and a digit.")
    return value


def clean_required_text(value: str, field: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError(f"{field} must not be empty.")
    return value


def clean_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None
