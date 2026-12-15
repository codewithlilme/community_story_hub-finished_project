"""Story creation, retrieval and deletion (with ownership enforcement)."""
import math
from datetime import datetime, timezone

from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.story import STORIES_COLLECTION, new_story_document
from app.models.user import USERS_COLLECTION
from app.schemas.story import StoryCreate, StoryListResponse, StoryResponse, StoryUpdate
from app.services.storage import ImageStorage
from app.services.tribe_service import TribeService
from app.utils.object_id import parse_object_id

STORY_NOT_FOUND = "Story not found."


class StoryService:
    def __init__(
        self,
        db: AsyncDatabase,
        settings: Settings,
        tribes: TribeService,
        storage: ImageStorage,
    ) -> None:
        self.stories = db[STORIES_COLLECTION]
        self.users = db[USERS_COLLECTION]
        self.settings = settings
        self.tribes = tribes
        self.storage = storage

    # ---------- create ----------
    async def create_story(self, author: dict, payload: StoryCreate) -> StoryResponse:
        tribe = await self.tribes.require_by_name(payload.tribe)  # rejects unapproved tribes
        document = new_story_document(
            author_id=author["_id"],  # from the authenticated session, never from the client
            title=payload.title,
            content=payload.content,
            tribe_id=tribe["_id"],
            tribe=tribe["name"],  # canonical spelling
            summary=payload.summary,
        )
        result = await self.stories.insert_one(document)
        document["_id"] = result.inserted_id
        return await self.to_response(document)

    # ---------- read ----------
    async def get_document(self, story_id: str) -> dict:
        story = await self.stories.find_one({
            "_id": parse_object_id(story_id, message=STORY_NOT_FOUND),
            "status": "published",
        })
        if story is None:
            raise NotFoundError(STORY_NOT_FOUND)
        return story

    async def get_story(self, story_id: str) -> StoryResponse:
        return await self.to_response(await self.get_document(story_id))

    async def list_stories(
        self,
        *,
        page: int,
        page_size: int,
        tribe: str | None = None,
        author_id: str | None = None,
    ) -> StoryListResponse:
        query: dict = {"status": "published"}
        if tribe:
            tribe_doc = await self.tribes.get_by_name(tribe)
            if tribe_doc is None:
                raise NotFoundError("Tribe/community not found.")
            query["tribe_id"] = tribe_doc["_id"]
        if author_id:
            author_oid = parse_object_id(author_id, message="Author not found.")
            if not await self.users.find_one({"_id": author_oid}, {"_id": 1}):
                raise NotFoundError("Author not found.")
            query["author_id"] = author_oid

        total = await self.stories.count_documents(query)
        cursor = (
            self.stories.find(query)
            .sort([("created_at", -1), ("_id", -1)])  # _id breaks ties -> stable pagination
            .skip((page - 1) * page_size)
            .limit(page_size)
        )
        documents = await cursor.to_list(length=page_size)
        return StoryListResponse(
            items=await self.to_responses(documents),
            total=total,
            page=page,
            page_size=page_size,
            pages=math.ceil(total / page_size) if total else 0,
        )

    # ---------- ownership / delete ----------
    async def require_owned(self, story_id: str, user: dict) -> dict:
        """404 if the story doesn't exist, 403 if it belongs to someone else."""
        story = await self.get_document(story_id)
        if story["author_id"] != user["_id"]:
            raise ForbiddenError("You can only modify your own stories.")
        return story

    async def delete_story(self, story_id: str, user: dict) -> None:
        story = await self.require_owned(story_id, user)
        # The author_id is part of the delete filter too, so ownership is enforced atomically
        result = await self.stories.delete_one({"_id": story["_id"], "author_id": user["_id"]})
        if result.deleted_count == 0:
            raise NotFoundError(STORY_NOT_FOUND)
        await run_in_threadpool(self.storage.delete, story.get("image"))

    async def update_story(self, story_id: str, user: dict, payload: StoryUpdate) -> StoryResponse:
        story = await self.require_owned(story_id, user)
        changes = payload.model_dump(exclude_unset=True)
        if "tribe" in changes:
            tribe = await self.tribes.require_by_name(changes.pop("tribe"))
            changes["tribe_id"] = tribe["_id"]
            changes["tribe"] = tribe["name"]
        if not changes:
            return await self.to_response(story)
        changes["updated_at"] = datetime.now(timezone.utc)
        result = await self.stories.update_one(
            {"_id": story["_id"], "author_id": user["_id"]}, {"$set": changes}
        )
        if result.matched_count != 1:
            raise NotFoundError(STORY_NOT_FOUND)
        return await self.get_story(story_id)

    async def delete_all_by_author(self, author_id: ObjectId) -> int:
        """Used by the account deletion policy: remove the user's stories and their media."""
        cursor = self.stories.find({"author_id": author_id, "image": {"$ne": None}}, {"image": 1})
        async for story in cursor:
            await run_in_threadpool(self.storage.delete, story.get("image"))
        result = await self.stories.delete_many({"author_id": author_id})
        return result.deleted_count

    # ---------- serialisation ----------
    def _image_url(self, filename: str | None) -> str | None:
        return f"{self.settings.media_url_prefix}/{filename}" if filename else None

    async def to_responses(self, documents: list[dict]) -> list[StoryResponse]:
        author_ids = list({d["author_id"] for d in documents})
        usernames: dict[ObjectId, str] = {}
        if author_ids:
            async for user in self.users.find({"_id": {"$in": author_ids}}, {"username": 1}):
                usernames[user["_id"]] = user["username"]
        return [
            StoryResponse(
                id=str(d["_id"]),
                author_id=str(d["author_id"]),
                author_username=usernames.get(d["author_id"]),
                title=d["title"],
                content=d["content"],
                tribe=d["tribe"],
                tribe_id=str(d["tribe_id"]),
                summary=d.get("summary"),
                image_url=self._image_url(d.get("image")),
                created_at=d["created_at"],
                updated_at=d.get("updated_at"),
            )
            for d in documents
        ]

    async def to_response(self, document: dict) -> StoryResponse:
        return (await self.to_responses([document]))[0]
