"""Application entry point.  Run with:  uvicorn app.main:create_app --factory --reload"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.core.config import Settings, get_settings
from app.core.database import create_client, ensure_indexes
from app.core.exceptions import AppError
from app.core.rate_limit import new_rate_buckets
from app.routers import auth, images, stories, tribes, users
from app.services.email_service import build_email_sender
from app.services.storage import LocalImageStorage
from app.services.tribe_service import TribeService


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    is_production = settings.environment == "production"

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        client = None
        if app.state.db is None:  # tests inject their own database beforehand
            client = create_client(settings)
            app.state.db = client[settings.mongodb_db_name]
        try:
            await ensure_indexes(app.state.db)
            await TribeService(app.state.db).seed_defaults()
            yield
        finally:
            if client is not None:
                await client.close()

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Backend for preserving and sharing stories from Kenyan communities.",
        lifespan=lifespan,
        docs_url=None if is_production else "/docs",
        redoc_url=None if is_production else "/redoc",
        openapi_url=None if is_production else "/openapi.json",
    )
    app.state.settings = settings
    app.state.db = None
    app.state.storage = LocalImageStorage(settings.upload_dir)
    app.state.email_sender = build_email_sender(settings)
    app.state.auth_rate_buckets = new_rate_buckets()

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Authorization", "Content-Type"],
        )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail}, headers=headers)

    for router in (auth.router, users.router, stories.router, images.router, tribes.router):
        app.include_router(router, prefix=settings.api_prefix)

    # Uploaded images are re-encoded by the server and have server-generated names
    app.mount(settings.media_url_prefix, StaticFiles(directory=app.state.storage.root), name="media")

    @app.get("/health", tags=["Health"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    # The dependency-free browser client is served by the same origin as the API.
    # Keep this catch-all mount last so API, health, and uploaded media routes win.
    frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
    if frontend_dir.is_dir():
        @app.get("/verify-email", include_in_schema=False)
        async def verification_page():
            return FileResponse(frontend_dir / "index.html")

        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

    return app
