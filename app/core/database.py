"""MongoDB connection and index management."""
from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import Settings
from app.models.session import SESSION_INDEXES, SESSIONS_COLLECTION
from app.models.story import STORIES_COLLECTION, STORY_INDEXES
from app.models.tribe import TRIBE_INDEXES, TRIBES_COLLECTION
from app.models.user import USER_INDEXES, USERS_COLLECTION

ALL_INDEXES = {
    USERS_COLLECTION: USER_INDEXES,
    STORIES_COLLECTION: STORY_INDEXES,
    TRIBES_COLLECTION: TRIBE_INDEXES,
    SESSIONS_COLLECTION: SESSION_INDEXES,
}


def create_client(settings: Settings) -> AsyncMongoClient:
    # tz_aware=True makes datetimes come back as UTC-aware objects
    return AsyncMongoClient(settings.mongodb_uri, tz_aware=True, serverSelectionTimeoutMS=30000)


async def ensure_indexes(db: AsyncDatabase) -> None:
    """Idempotent: creates the unique/lookup indexes the application relies on."""
    for collection, indexes in ALL_INDEXES.items():
        for keys, options in indexes:
            await db[collection].create_index(keys, **options)
