"""Shape of documents in the `tribes` collection and their indexes."""
from datetime import datetime, timezone
from typing import TypedDict

from bson import ObjectId
from pymongo import ASCENDING

TRIBES_COLLECTION = "tribes"


class TribeDocument(TypedDict, total=False):
    _id: ObjectId
    name: str
    name_lower: str
    description: str | None
    active: bool
    created_at: datetime


TRIBE_INDEXES = [
    ([("name_lower", ASCENDING)], {"unique": True, "name": "uq_tribes_name_lower"}),
]


def new_tribe_document(name: str, description: str | None = None) -> dict:
    return {
        "name": name,
        "name_lower": name.strip().lower(),
        "description": description,
        "active": True,
        "created_at": datetime.now(timezone.utc),
    }
