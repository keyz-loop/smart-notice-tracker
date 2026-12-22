from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    admin,
    ai,
    feedback,
    health,
    installations,
    notices,
    notifications,
    reminders,
    sources,
    trackers,
)
from app.config import get_settings
from app.database.seed_sources import seed_catalog_sources
from app.database.session import get_session_factory, init_db
from app.monitoring.engine import enqueue_or_run_due_sources
from app.notifications.service import dispatch_due_deadline_reminders

logger = logging.getLogger("snt.api")


async def _embedded_scheduler_loop(interval_seconds: int) -> None:
    factory = get_session_factory()
    while True:
        try:
            with factory() as db:
                await enqueue_or_run_due_sources(db, limit=15)
                await dispatch_due_deadline_reminders(db)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Embedded scheduler cycle failed: %s", exc)
        await asyncio.sleep(max(interval_seconds, 30))


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    init_db()
    factory = get_session_factory()
    with factory() as db:
        seed_catalog_sources(db)
    settings = get_settings()
    task: asyncio.Task[None] | None = None
    if settings.embedded_scheduler:
        logger.info(
            "Starting embedded monitoring scheduler (interval=%ds)",
            settings.embedded_scheduler_interval_seconds,
        )
        task = asyncio.create_task(
            _embedded_scheduler_loop(settings.embedded_scheduler_interval_seconds)
        )
    try:
        yield
    finally:
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Smart Notice Tracker API",
        version="1.0.0",
        description=(
            "Public notice monitoring API supporting anonymous installations, shared-source "
            "monitoring, PDF/OCR extraction, multilingual summaries, grounded Q&A, push/in-app "
            "notifications, reminders, recovery, and admin operations."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins if settings.is_production else ["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def _unhandled_exception(_request: Request, exc: Exception) -> JSONResponse:
        if settings.app_debug:
            detail = str(exc)
        else:
            detail = "Something went wrong on the server. Please try again later."
        return JSONResponse(status_code=500, content={"ok": False, "message": detail})

    # Health & public status
    app.include_router(health.router)

    # Versioned REST API
    prefix = "/api/v1"
    app.include_router(installations.router, prefix=prefix)
    app.include_router(sources.router, prefix=prefix)
    app.include_router(trackers.router, prefix=prefix)
    app.include_router(notices.router, prefix=prefix)
    app.include_router(ai.router, prefix=prefix)
    app.include_router(reminders.router, prefix=prefix)
    app.include_router(notifications.router, prefix=prefix)
    app.include_router(feedback.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)

    @app.get("/")
    def root() -> dict:
        return {
            "name": settings.app_name,
            "version": "1.0.0",
            "docs": "/docs",
            "health": "/health",
            "disclaimer": "Independent public utility. Not affiliated with or endorsed by any government body.",
        }

    return app


app = create_app()
