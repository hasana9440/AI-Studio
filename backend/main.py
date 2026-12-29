from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import api_router
from app.core.config import settings
from app.core.database import get_connection, init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_directories()
    init_db()
    # Single-worker desktop app. Render threads cannot survive a process restart.
    with get_connection() as conn:
        conn.execute("""UPDATE projects SET status='ready', progress=0, video_url=NULL,
                        stage='render_failed', error_message='MP4 export interrupted. Export again.'
                        WHERE status='generating' AND stage LIKE 'render_%'""")
        conn.execute("""UPDATE generation_jobs SET status='failed', stage='render_failed',
                        completed_at=CURRENT_TIMESTAMP WHERE status='generating' AND stage LIKE 'render_%'""")
    yield


def create_app() -> FastAPI:
    settings.ensure_directories()
    init_db()

    application = FastAPI(
        title=settings.app_name,
        description=settings.app_description,
        version=settings.app_version,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.mount("/media", StaticFiles(directory=str(settings.media_dir)), name="media")
    application.include_router(api_router)
    return application


app = create_app()
