import asyncio
from collections import deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import jwt
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.availability import MockAvailability, OfflineAvailability
from app.bookings import router as bookings_router
from app.config import Settings, postgres_url
from app.inbox import router as inbox_router
from app.jobs import router as jobs_router
from app.matchday import router as matchday_router
from app.membership import router
from app.push import router as push_router
from app.username_auth import router as username_router


def create_app(settings: Settings) -> FastAPI:
    engine: AsyncEngine | None = None

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        nonlocal engine
        if settings.database_url and (value := settings.database_url.get_secret_value()):
            engine = create_async_engine(
                postgres_url(value),
                pool_size=settings.db_pool_size,
                max_overflow=settings.db_max_overflow,
                pool_pre_ping=True,
                hide_parameters=True,
                connect_args={"connect_timeout": 3},
            )
        api.state.engine = engine
        try:
            yield
        finally:
            if engine is not None:
                await engine.dispose()
                engine = None

    api = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
    api.state.settings = settings
    api.state.clock = None
    api.state.availability = (
        OfflineAvailability(settings.offline_venue_directory)
        if settings.offline_venue_directory
        else MockAvailability()
    )
    api.state.signup_attempts = deque()
    api.include_router(username_router)
    api.include_router(push_router)
    api.include_router(inbox_router)
    api.include_router(jobs_router)
    api.state.issuer = settings.supabase_url.rstrip("/") + "/auth/v1"
    api.state.audience = settings.supabase_jwt_audience
    api.state.jwks = (
        jwt.PyJWKClient(api.state.issuer + "/.well-known/jwks.json", timeout=4)
        if settings.supabase_url
        else None
    )
    api.include_router(router)
    api.include_router(matchday_router)
    api.include_router(bookings_router)
    api.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @api.get("/health", tags=["Health"])
    async def health_check() -> dict[str, str]:
        return {"status": "ok"}

    @api.get("/ready", tags=["Health"])
    async def readiness() -> dict[str, str]:
        if engine is not None:
            try:
                async with asyncio.timeout(4), engine.connect() as connection:
                    await connection.execute(text("SELECT 1"))
                return {"status": "ready"}
            except SQLAlchemyError, TimeoutError, OSError:
                pass
        raise HTTPException(503, detail="Database unavailable")

    return api


app = create_app(Settings())
