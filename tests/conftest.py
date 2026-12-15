import os
import tempfile

# Test configuration must be in the environment BEFORE the app is imported.
os.environ.update(
    {
        "SECRET_KEY": "unit-test-secret-key-which-is-definitely-long-enough-1234",
        "ENVIRONMENT": "testing",
        "EMAIL_BACKEND": "memory",
        "UPLOAD_DIR": tempfile.mkdtemp(prefix="csh-test-uploads-"),
        "MONGODB_DB_NAME": "csh_test",
        "CORS_ORIGINS": "[]",
    }
)

import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from mongomock_motor import AsyncMongoMockClient  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.core.database import ensure_indexes  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.tribe_service import TribeService  # noqa: E402
from tests.helpers import create_user  # noqa: E402


@pytest_asyncio.fixture
async def app():
    """A fresh app + fresh in-memory MongoDB for every test (full isolation)."""
    settings = Settings()
    application = create_app(settings)
    db = AsyncMongoMockClient(tz_aware=True)[settings.mongodb_db_name]
    application.state.db = db
    await ensure_indexes(db)
    await TribeService(db).seed_defaults()
    return application


@pytest_asyncio.fixture
async def client(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture
async def alice(client):
    return await create_user(client, "alice@example.com", "alice")


@pytest_asyncio.fixture
async def bob(client):
    return await create_user(client, "bob@example.com", "bob")
