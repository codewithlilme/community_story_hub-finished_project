"""FastAPI dependency providers: wiring of settings, db, services and auth."""
from dataclasses import dataclass

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import Settings
from app.core.exceptions import UnauthorizedError
from app.services.auth_service import AuthService
from app.services.email_service import EmailSender
from app.services.image_service import ImageService
from app.services.storage import ImageStorage
from app.services.story_service import StoryService
from app.services.tribe_service import TribeService
from app.services.user_service import UserService

bearer_scheme = HTTPBearer(auto_error=False, description="Paste the access token from /auth/login")


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> AsyncDatabase:
    db = request.app.state.db
    if db is None:
        raise RuntimeError("Database is not initialised.")
    return db


def get_storage(request: Request) -> ImageStorage:
    return request.app.state.storage


def get_email_sender(request: Request) -> EmailSender:
    return request.app.state.email_sender


def get_tribe_service(db: AsyncDatabase = Depends(get_db)) -> TribeService:
    return TribeService(db)


def get_story_service(
    db: AsyncDatabase = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    tribes: TribeService = Depends(get_tribe_service),
    storage: ImageStorage = Depends(get_storage),
) -> StoryService:
    return StoryService(db, settings, tribes, storage)


def get_auth_service(
    db: AsyncDatabase = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    email_sender: EmailSender = Depends(get_email_sender),
) -> AuthService:
    return AuthService(db, settings, email_sender)


def get_user_service(
    db: AsyncDatabase = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    stories: StoryService = Depends(get_story_service),
) -> UserService:
    return UserService(db, settings, stories)


def get_image_service(
    db: AsyncDatabase = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    storage: ImageStorage = Depends(get_storage),
    stories: StoryService = Depends(get_story_service),
) -> ImageService:
    return ImageService(db, settings, storage, stories)


@dataclass
class AuthContext:
    user: dict
    session_id: str


async def get_auth_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    auth: AuthService = Depends(get_auth_service),
) -> AuthContext:
    if credentials is None:
        raise UnauthorizedError("Not authenticated.")
    user, session_id = await auth.authenticate_token(credentials.credentials)
    return AuthContext(user=user, session_id=session_id)


async def get_current_user(ctx: AuthContext = Depends(get_auth_context)) -> dict:
    """The authenticated user's Mongo document. This is the ONLY source of author/owner IDs."""
    return ctx.user
