from __future__ import annotations

import time

from fastapi import APIRouter, Query

from app.core.config import settings
from app.core.database import check_db_health
from app.models.schemas import HealthResponse, ProjectStatsResponse
from app.services.media_service import get_elevenlabs_credits
from app.services.project_service import get_stats
from app.services.script_service import STUDIO_PRESETS

router = APIRouter(tags=["health"])


@router.get("/")
def home():
    return {
        "message": f"Welcome to {settings.app_name}!",
        "status": "Backend is running successfully",
        "version": settings.app_version,
        "docs": "/docs",
    }


@router.get("/health", response_model=HealthResponse)
def health_check():
    db_ok = check_db_health()
    return HealthResponse(
        status="UP" if db_ok else "DEGRADED",
        version=settings.app_version,
        database="connected" if db_ok else "error",
        uptime_seconds=round(time.time() - settings.started_at, 2),
        capabilities=settings.capabilities,
    )


@router.get("/api/presets")
def get_presets():
    return {
        **STUDIO_PRESETS,
        "capabilities": settings.capabilities,
    }


@router.get("/api/stats", response_model=ProjectStatsResponse)
def read_stats():
    return ProjectStatsResponse(**get_stats())


@router.get("/api/providers/credits")
def read_provider_credits(refresh: bool = Query(default=False)):
    return {
        "tts": get_elevenlabs_credits(force_refresh=refresh),
    }
