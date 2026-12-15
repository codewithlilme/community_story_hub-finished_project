"""Registration, login/logout, session handling and email verification."""
import logging
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, UnauthorizedError
from app.core.security import (
    ACCESS,
    EMAIL_VERIFICATION,
    REFRESH,
    create_access_token,
    create_email_verification_token,
    create_refresh_token,
    decode_token,
    get_dummy_hash,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.session import SESSIONS_COLLECTION
from app.models.user import USERS_COLLECTION, new_user_document
from app.services.email_service import EmailSender
from app.utils.object_id import parse_object_id
from app.utils.validators import normalize_email

logger = logging.getLogger(__name__)

EMAIL_TAKEN = "An account already exists under this email address."
USERNAME_TAKEN = "This username is already taken."
INVALID_CREDENTIALS = "Invalid email or password."


def conflict_from_duplicate_key(exc: DuplicateKeyError) -> ConflictError:
    """Translate a unique-index violation (e.g. a race between two requests)."""
    return ConflictError(USERNAME_TAKEN if "username" in str(exc).lower() else EMAIL_TAKEN)


class AuthService:
    def __init__(self, db: AsyncDatabase, settings: Settings, email_sender: EmailSender) -> None:
        self.users = db[USERS_COLLECTION]
        self.sessions = db[SESSIONS_COLLECTION]
        self.settings = settings
        self.email_sender = email_sender

    # ---------- registration ----------
    async def register(self, *, email: str, username: str, password: str) -> dict:
        email = normalize_email(email)
        if await self.users.find_one({"email": email}, {"_id": 1}):
            raise ConflictError(EMAIL_TAKEN)
        if await self.users.find_one({"username_lower": username.lower()}, {"_id": 1}):
            raise ConflictError(USERNAME_TAKEN)

        password_hash = await run_in_threadpool(hash_password, password)
        document = new_user_document(email=email, username=username, password_hash=password_hash)
        try:
            result = await self.users.insert_one(document)
        except DuplicateKeyError as exc:
            raise conflict_from_duplicate_key(exc) from exc
        document["_id"] = result.inserted_id

        await self._send_verification_email(document)
        return document

    # ---------- login / logout ----------
    async def login(self, *, email: str | None, username: str | None, password: str) -> tuple[str, str, int]:
        query = {"email": normalize_email(email)} if email else {"username_lower": username.strip().lower()}
        user = await self.users.find_one(query)
        if user is None:
            # Spend the same time as a real check so response timing doesn't reveal valid emails
            await run_in_threadpool(verify_password, password, get_dummy_hash())
            raise UnauthorizedError(INVALID_CREDENTIALS)
        if not await run_in_threadpool(verify_password, password, user["password_hash"]):
            raise UnauthorizedError(INVALID_CREDENTIALS)
        if user["password_hash"].startswith(("$2a$", "$2b$", "$2y$")):
            upgraded_hash = await run_in_threadpool(hash_password, password)
            await self.users.update_one(
                {"_id": user["_id"], "password_hash": user["password_hash"]},
                {"$set": {"password_hash": upgraded_hash, "updated_at": datetime.now(timezone.utc)}},
            )
        if user.get("account_status", "active") != "active":
            raise UnauthorizedError(INVALID_CREDENTIALS)
        if self.settings.require_email_verification and not user.get("is_email_verified"):
            raise ForbiddenError("Please verify your email address before logging in.")

        session_id = uuid.uuid4().hex
        token, access_jti, _ = create_access_token(str(user["_id"]), self.settings, session_id)
        refresh_token, expires_at = create_refresh_token(session_id, self.settings)
        await self.sessions.insert_one(
            {
                "jti": session_id,
                "access_jti": access_jti,
                "refresh_token_hash": hash_refresh_token(refresh_token),
                "user_id": user["_id"],
                "created_at": datetime.now(timezone.utc),
                "expires_at": expires_at,
            }
        )
        return token, refresh_token, self.settings.access_token_expire_minutes * 60

    async def refresh(self, refresh_token: str) -> tuple[str, str, int]:
        invalid = UnauthorizedError("Invalid or expired refresh token.")
        try:
            claims = decode_token(refresh_token, self.settings, REFRESH)
        except jwt.PyJWTError as exc:
            raise invalid from exc
        session_id = claims.get("sub")
        if not isinstance(session_id, str):
            raise invalid
        session = await self.sessions.find_one(
            {
                "jti": session_id,
                "refresh_token_hash": hash_refresh_token(refresh_token),
                "revoked_at": None,
            }
        )
        now = datetime.now(timezone.utc)
        if session is None or session["expires_at"] <= now:
            raise invalid
        new_refresh, expires_at = create_refresh_token(session_id, self.settings)
        access, access_jti, _ = create_access_token(str(session["user_id"]), self.settings, session_id)
        # The old refresh token becomes unusable immediately. Compare it in the
        # update filter to make simultaneous replays safe.
        result = await self.sessions.update_one(
            {
                "_id": session["_id"],
                "refresh_token_hash": hash_refresh_token(refresh_token),
                "revoked_at": None,
            },
            {"$set": {
                "refresh_token_hash": hash_refresh_token(new_refresh),
                "access_jti": access_jti,
                "expires_at": expires_at,
            }},
        )
        if result.modified_count != 1:
            raise invalid
        return access, new_refresh, self.settings.access_token_expire_minutes * 60

    async def logout(self, session_id: str) -> None:
        await self.sessions.update_one(
            {"jti": session_id, "revoked_at": None},
            {"$set": {"revoked_at": datetime.now(timezone.utc), "revocation_reason": "logout"}},
        )

    async def authenticate_token(self, token: str) -> tuple[dict, str]:
        """Validate the JWT signature/expiry AND that its server-side session still exists."""
        try:
            claims = decode_token(token, self.settings, ACCESS)
        except jwt.PyJWTError as exc:
            raise UnauthorizedError("Invalid or expired token.") from exc

        user_id = parse_object_id(claims["sub"], error=UnauthorizedError, message="Invalid token.")
        jti = claims.get("sid")
        if not jti or not await self.sessions.find_one(
            {
                "jti": jti,
                "user_id": user_id,
                "access_jti": claims.get("jti"),
                "revoked_at": None,
            },
            {"_id": 1},
        ):
            raise UnauthorizedError("Session has ended. Please log in again.")

        user = await self.users.find_one({"_id": user_id})
        if user is None or user.get("account_status", "active") != "active":
            raise UnauthorizedError("Account no longer exists.")
        return user, jti

    # ---------- email verification ----------
    async def verify_email(self, token: str) -> None:
        invalid = BadRequestError("This verification link is invalid or has expired.")
        try:
            claims = decode_token(token, self.settings, EMAIL_VERIFICATION)
        except jwt.PyJWTError as exc:
            raise invalid from exc
        user_id = parse_object_id(claims["sub"], error=BadRequestError, message=invalid.detail)
        # Match-and-unset atomically makes a verification token one-time-use.
        result = await self.users.update_one(
            {
                "_id": user_id,
                "email": claims.get("email"),
                "verification_token_hash": hash_refresh_token(token),
                "verification_expires_at": {"$gt": datetime.now(timezone.utc)},
            },
            {
                "$set": {"is_email_verified": True, "updated_at": datetime.now(timezone.utc)},
                "$unset": {"verification_token_hash": "", "verification_expires_at": ""},
            },
        )
        if result.modified_count != 1:
            raise invalid

    async def resend_verification(self, email: str) -> None:
        """Silently does nothing for unknown/already-verified emails (no account enumeration)."""
        user = await self.users.find_one({"email": normalize_email(email)})
        if user and not user.get("is_email_verified"):
            await self._send_verification_email(user)

    async def _send_verification_email(self, user: dict) -> None:
        token = create_email_verification_token(str(user["_id"]), user["email"], self.settings)
        await self.users.update_one(
            {"_id": user["_id"]},
            {"$set": {
                "verification_token_hash": hash_refresh_token(token),
                "verification_expires_at": datetime.now(timezone.utc)
                + timedelta(hours=self.settings.email_verification_expire_hours),
            }},
        )
        link = f"{self.settings.email_verification_url}?token={token}"
        body = (
            f"Hello {user['username']},\n\n"
            "Welcome to Community Story Hub! Please confirm your email address:\n\n"
            f"{link}\n\n"
            f"This link expires in {self.settings.email_verification_expire_hours} hours. "
            "If you did not create an account, you can ignore this message."
        )
        try:
            await self.email_sender.send(user["email"], "Verify your Community Story Hub email", body)
        except Exception:  # never fail registration because the mail server is down
            logger.exception("Could not send verification email to user %s", user["_id"])
