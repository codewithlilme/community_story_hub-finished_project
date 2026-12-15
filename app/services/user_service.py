"""Account management for an already-authenticated user."""
from datetime import datetime, timezone

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.core.exceptions import ConflictError, ForbiddenError
from app.core.security import verify_password
from app.models.session import SESSIONS_COLLECTION
from app.models.user import USERS_COLLECTION
from app.services.auth_service import USERNAME_TAKEN
from app.services.story_service import StoryService


class UserService:
    def __init__(self, db: AsyncDatabase, settings: Settings, stories: StoryService) -> None:
        self.users = db[USERS_COLLECTION]
        self.sessions = db[SESSIONS_COLLECTION]
        self.settings = settings
        self.stories = stories

    async def change_username(self, user: dict, new_username: str) -> dict:
        taken = await self.users.find_one(
            {"username_lower": new_username.lower(), "_id": {"$ne": user["_id"]}}, {"_id": 1}
        )
        if taken:
            raise ConflictError(USERNAME_TAKEN)
        try:
            await self.users.update_one(
                {"_id": user["_id"]},
                {"$set": {
                    "username": new_username,
                    "username_lower": new_username.lower(),
                    "updated_at": datetime.now(timezone.utc),
                }},
            )
        except DuplicateKeyError as exc:  # lost a race with another request
            raise ConflictError(USERNAME_TAKEN) from exc
        return await self.users.find_one({"_id": user["_id"]})

    async def delete_account(self, user: dict, password: str) -> None:
        """Account deletion policy: after the password is confirmed we
        (1) revoke every session, (2) permanently delete the user's stories and
        uploaded images, (3) delete the account itself."""
        if not await run_in_threadpool(verify_password, password, user["password_hash"]):
            raise ForbiddenError("Incorrect password. Your account was not deleted.")

        await self.sessions.update_many(
            {"user_id": user["_id"], "revoked_at": None},
            {"$set": {
                "revoked_at": datetime.now(timezone.utc),
                "revocation_reason": "account_deletion",
            }},
        )
        await self.stories.delete_all_by_author(user["_id"])
        await self.users.delete_one({"_id": user["_id"]})
