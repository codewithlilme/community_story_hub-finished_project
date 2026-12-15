"""Attach, replace and remove a story's image."""
from datetime import datetime, timezone

from fastapi import UploadFile
from pymongo.asynchronous.database import AsyncDatabase
from pymongo import ReturnDocument
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.core.exceptions import NotFoundError, UnsupportedImageError
from app.models.story import STORIES_COLLECTION
from app.schemas.story import StoryResponse
from app.services.storage import ImageStorage
from app.services.story_service import STORY_NOT_FOUND, StoryService
from app.utils.image_validation import validate_and_sanitize_image
from app.utils.uploads import read_upload_limited


class ImageService:
    def __init__(
        self,
        db: AsyncDatabase,
        settings: Settings,
        storage: ImageStorage,
        stories: StoryService,
    ) -> None:
        self.stories_collection = db[STORIES_COLLECTION]
        self.settings = settings
        self.storage = storage
        self.stories = stories

    async def set_image(self, story_id: str, user: dict, upload: UploadFile) -> StoryResponse:
        """Upload a new image, or replace the existing one."""
        story = await self.stories.require_owned(story_id, user)  # 404 / 403 before touching data

        data = await read_upload_limited(upload, self.settings.max_image_bytes)
        processed = await run_in_threadpool(
            validate_and_sanitize_image, data, max_pixels=self.settings.max_image_pixels
        )
        if upload.content_type != processed.content_type:
            raise UnsupportedImageError("The declared MIME type does not match the image content.")
        new_filename = await run_in_threadpool(self.storage.save, processed.data, processed.extension)

        try:
            updated = await self.stories_collection.find_one_and_update(
                {"_id": story["_id"], "author_id": user["_id"]},
                {"$set": {"image": new_filename, "updated_at": datetime.now(timezone.utc)}},
                return_document=ReturnDocument.AFTER,
            )
        except Exception:
            await run_in_threadpool(self.storage.delete, new_filename)
            raise
        if updated is None:  # story vanished meanwhile
            await run_in_threadpool(self.storage.delete, new_filename)
            raise NotFoundError(STORY_NOT_FOUND)

        await run_in_threadpool(self.storage.delete, story.get("image"))  # drop the replaced file
        return await self.stories.to_response(updated)

    async def remove_image(self, story_id: str, user: dict) -> StoryResponse:
        story = await self.stories.require_owned(story_id, user)
        updated = await self.stories_collection.find_one_and_update(
            {"_id": story["_id"], "author_id": user["_id"]},
            {"$set": {"image": None, "updated_at": datetime.now(timezone.utc)}},
            return_document=ReturnDocument.AFTER,
        )
        if updated is None:
            raise NotFoundError(STORY_NOT_FOUND)
        await run_in_threadpool(self.storage.delete, story.get("image"))
        return await self.stories.to_response(updated)
