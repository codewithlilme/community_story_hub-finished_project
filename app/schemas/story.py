from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import UTCDateTime
from app.utils.validators import clean_optional_text, clean_required_text


class StoryCreate(BaseModel):
    """Client input. `extra=forbid` means clients cannot even attempt to supply
    author_id, created_at, or image paths: those are set by the server."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(max_length=200)
    content: str = Field(max_length=50_000)
    tribe: str = Field(max_length=100, description="Name of an approved tribe/community")
    summary: str | None = Field(default=None, max_length=500)

    @field_validator("title")
    @classmethod
    def _title(cls, value: str) -> str:
        return clean_required_text(value, "Title")

    @field_validator("content")
    @classmethod
    def _content(cls, value: str) -> str:
        return clean_required_text(value, "Story content")

    @field_validator("tribe")
    @classmethod
    def _tribe(cls, value: str) -> str:
        return clean_required_text(value, "Tribe/community")

    @field_validator("summary")
    @classmethod
    def _summary(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class StoryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=200)
    content: str | None = Field(default=None, max_length=50_000)
    tribe: str | None = Field(default=None, max_length=100)
    summary: str | None = Field(default=None, max_length=500)

    @field_validator("title", "content", "tribe")
    @classmethod
    def _required_text(cls, value: str | None, info):
        if value is None:
            raise ValueError(f"{info.field_name.capitalize()} cannot be null.")
        return clean_required_text(value, info.field_name)

    @field_validator("summary")
    @classmethod
    def _summary(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class StoryResponse(BaseModel):
    id: str
    author_id: str
    author_username: str | None = None
    title: str
    content: str
    tribe: str
    tribe_id: str
    summary: str | None = None
    image_url: str | None = None
    created_at: UTCDateTime
    updated_at: UTCDateTime | None = None


class StoryListResponse(BaseModel):
    items: list[StoryResponse]
    total: int
    page: int
    page_size: int
    pages: int
