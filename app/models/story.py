"""Shape of documents in the `stories` collection and their indexes."""
from datetime import datetime, timezone
from typing import TypedDict

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING

STORIES_COLLECTION = "stories"


class StoryDocument(TypedDict, total=False):
    _id: ObjectId
    author_id: ObjectId   # reference to users._id (set from the auth session only)
    title: str
    content: str
    tribe_id: ObjectId    # reference to tribes._id
    tribe: str            # canonical tribe name (denormalised for fast reads)
    summary: str | None
    image: str | None     # stored filename, never a client-supplied path
    created_at: datetime  # UTC, generated server-side
    updated_at: datetime
    status: str


STORY_INDEXES = [
    ([("created_at", DESCENDING)], {"name": "ix_stories_created_at"}),
    ([("author_id", ASCENDING), ("created_at", DESCENDING)], {"name": "ix_stories_author"}),
    ([("tribe_id", ASCENDING), ("created_at", DESCENDING)], {"name": "ix_stories_tribe"}),
]


def new_story_document(
    *,
    author_id: ObjectId,
    title: str,
    content: str,
    tribe_id: ObjectId,
    tribe: str,
    summary: str | None,
) -> dict:
    return {
        "author_id": author_id,
        "title": title,
        "content": content,
        "tribe_id": tribe_id,
        "tribe": tribe,
        "summary": summary,
        "image": None,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
        "status": "published",
    }
