from pydantic import BaseModel, Field, field_validator

from app.schemas.common import UTCDateTime
from app.utils.validators import validate_username


class UserResponse(BaseModel):
    """Public view of an account. The password hash is never included."""

    id: str
    email: str
    username: str
    is_email_verified: bool
    created_at: UTCDateTime

    @classmethod
    def from_document(cls, doc: dict) -> "UserResponse":
        return cls(
            id=str(doc["_id"]),
            email=doc["email"],
            username=doc["username"],
            is_email_verified=doc.get("is_email_verified", False),
            created_at=doc["created_at"],
        )


class UsernameUpdateRequest(BaseModel):
    username: str

    @field_validator("username")
    @classmethod
    def _username(cls, value: str) -> str:
        return validate_username(value)


class DeleteAccountRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)
