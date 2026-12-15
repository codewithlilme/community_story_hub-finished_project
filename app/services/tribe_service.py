"""Approved tribe/community management, independent of story creation logic."""
from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from app.core.exceptions import UnprocessableError
from app.data.tribes import APPROVED_TRIBES
from app.models.tribe import TRIBES_COLLECTION, new_tribe_document


class TribeService:
    def __init__(self, db: AsyncDatabase) -> None:
        self.tribes = db[TRIBES_COLLECTION]

    async def seed_defaults(self) -> None:
        """Insert approved tribes that are missing. Never overwrites existing entries."""
        for entry in APPROVED_TRIBES:
            if await self.tribes.find_one({"name_lower": entry["name"].lower()}, {"_id": 1}):
                continue
            try:
                await self.tribes.insert_one(new_tribe_document(entry["name"], entry["description"]))
            except DuplicateKeyError:  # another instance seeded it concurrently
                pass

    async def list_all(self) -> list[dict]:
        return await self.tribes.find({"active": {"$ne": False}}).sort("name_lower", 1).to_list(length=1000)

    async def get_by_name(self, name: str) -> dict | None:
        return await self.tribes.find_one({"name_lower": name.strip().lower(), "active": {"$ne": False}})

    async def get_by_id(self, tribe_id: ObjectId) -> dict | None:
        return await self.tribes.find_one({"_id": tribe_id, "active": {"$ne": False}})

    async def require_by_name(self, name: str) -> dict:
        tribe = await self.get_by_name(name)
        if tribe is None:
            raise UnprocessableError(
                f"'{name}' is not an approved tribe/community. See GET /tribes for the approved list."
            )
        return tribe
