"""Shape of documents in the `users` collection and their indexes."""
from datetime import datetime, timezone
from typing import TypedDict

from bson import ObjectId
from pymongo import ASCENDING

USERS_COLLECTION = "users"


class UserDocument(TypedDict, total=False):
    _id: ObjectId
    email: str            # always stored lowercase -> case-insensitive uniqueness
    username: str         # as the user typed it (display form)
    username_lower: str   # lowercase copy used for the unique index
    password_hash: str    # Argon2id hash; the plaintext is never stored
    is_email_verified: bool
    account_status: str
    created_at: datetime  # UTC
    updated_at: datetime


USER_INDEXES = [
    ([("email", ASCENDING)], {"unique": True, "name": "uq_users_email"}),
    ([("username_lower", ASCENDING)], {"unique": True, "name": "uq_users_username_lower"}),
]


def new_user_document(*, email: str, username: str, password_hash: str) -> dict:
    return {
        "email": email.strip().lower(),
        "username": username,
        "username_lower": username.lower(),
        "password_hash": password_hash,
        "is_email_verified": False,
        "account_status": "active",
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }
