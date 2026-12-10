from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.connectors.tiktok  # noqa: F401  (registers connector)
import app.connectors.youtube  # noqa: F401  (registers connector)
from app.api.routes import router
from app.config import Settings, get_settings
from app.db import Database


def create_app(settings: Settings | None = None, graph: Any | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await app.state.db.init()
        yield
        await app.state.db.close()

    app = FastAPI(title="Viral Content Agent", lifespan=lifespan)
    app.state.db = Database(settings.database_url)
    app.state.graph = graph  # built lazily on first search when None
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    app.include_router(router)
    return app


app = create_app()
