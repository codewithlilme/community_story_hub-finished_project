"""Server-side sessions. A JWT is only valid while its `jti` exists here, which is
what lets us revoke tokens on logout and account deletion."""
from datetime import datetime
from typing import TypedDict

from bson import ObjectId
from pymongo import ASCENDING

SESSIONS_COLLECTION = "sessions"


class SessionDocument(TypedDict, total=False):
    jti: str
    access_jti: str
    refresh_token_hash: str
    user_id: ObjectId
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None
    revocation_reason: str | None


SESSION_INDEXES = [
    ([("jti", ASCENDING)], {"unique": True, "name": "uq_sessions_jti"}),
    ([("user_id", ASCENDING)], {"name": "ix_sessions_user"}),
    ([ ("refresh_token_hash", ASCENDING) ], {"unique": True, "name": "uq_sessions_refresh_hash"}),
    # MongoDB removes expired sessions automatically
    ([("expires_at", ASCENDING)], {"expireAfterSeconds": 0, "name": "ttl_sessions_expires_at"}),
]
