import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import app.connectors.tiktok  # noqa: F401  (registers connector)
import app.connectors.youtube  # noqa: F401  (registers connector)
import app.models.report  # noqa: F401  (registers report tables on Base)
from app.api.cron import router as cron_router
from app.api.exports import router as exports_router
from app.api.reports import router as reports_router
from app.api.routes import router
from app.config import Settings, get_settings
from app.db import Database
from app.services.scheduler import start_scheduler, stop_scheduler

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None, graph: Any | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            await app.state.db.init()
        except Exception:
            logger.exception(
                "DB unavailable at startup after retries; starting in degraded mode, "
                "will lazily retry on first DB use"
            )
        app.state.scheduler = start_scheduler(app.state.db)
        yield
        stop_scheduler(app.state.scheduler)
        await app.state.db.close()

    app = FastAPI(title="Viral Content Agent", lifespan=lifespan)
    app.state.db = Database(settings.database_url)
    app.state.settings = settings
    app.state.graph = graph  # built lazily on first search when None
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    async def health():
        db: Database = app.state.db
        if not db.ready:
            try:
                await db.ensure_init()
            except Exception:
                logger.warning("health check: database unavailable")
                return JSONResponse(status_code=503, content={"status": "degraded", "db": "down"})
        return {"status": "ok", "db": "ok"}

    app.include_router(exports_router)  # before `router` so /api/library/pdf is matched first
    app.include_router(router)
    app.include_router(reports_router)
    app.include_router(cron_router)
    return app


app = create_app()
