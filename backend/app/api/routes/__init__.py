from fastapi import APIRouter

from app.api.routes import health, projects, scripts

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(scripts.router, prefix="/api/scripts", tags=["scripts"])
api_router.include_router(projects.router, prefix="/api/projects", tags=["projects"])
