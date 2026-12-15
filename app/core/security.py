"""Password hashing and token helpers."""
import uuid
from datetime import datetime, timedelta, timezone
import hashlib
from functools import lru_cache
import bcrypt
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import Settings

ACCESS = "access"
EMAIL_VERIFICATION = "email_verification"
REFRESH = "refresh"
_password_hasher = PasswordHasher()


# ---------- passwords ----------
def hash_password(password: str) -> str:
    """Hash a password using Argon2id (the argon2-cffi default variant)."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        if password_hash.startswith(("$2a$", "$2b$", "$2y$")):
            return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
        return _password_hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError, ValueError, TypeError):
        return False


@lru_cache
def get_dummy_hash() -> str:
    """Used to burn equal CPU time when the email is unknown (reduces timing leaks)."""
    return hash_password("dummy-password-for-timing")


def hash_refresh_token(token: str) -> str:
    """Persist only a one-way digest of a refresh token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ---------- tokens ----------
def create_access_token(user_id: str, settings: Settings, session_id: str) -> tuple[str, str, datetime]:
    """Returns (token, access_jti, expires_at), bound to a revocable session ID."""
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.access_token_expire_minutes)
    jti = uuid.uuid4().hex
    payload = {"sub": user_id, "jti": jti, "sid": session_id, "type": ACCESS, "iat": now, "exp": expires}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm), jti, expires


def create_email_verification_token(user_id: str, email: str, settings: Settings) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "type": EMAIL_VERIFICATION,
        "iat": now,
        "exp": now + timedelta(hours=settings.email_verification_expire_hours),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(session_id: str, settings: Settings) -> tuple[str, datetime]:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=settings.refresh_token_expire_days)
    payload = {"sub": session_id, "jti": uuid.uuid4().hex, "type": REFRESH, "iat": now, "exp": expires}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm), expires


def decode_token(token: str, settings: Settings, expected_type: str) -> dict:
    """Raises jwt.PyJWTError if the token is invalid, expired or of the wrong type."""
    claims = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["exp", "sub", "type"]},
    )
    if claims.get("type") != expected_type:
        raise jwt.InvalidTokenError("Wrong token type.")
    return claims
