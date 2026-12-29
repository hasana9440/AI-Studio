
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(
    title="Rahasya AI Studio",
    description="AI-powered Telugu video creation platform",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class VideoProjectCreate(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    script: str = Field(min_length=10, max_length=5000)
    duration: int = Field(default=60, ge=15, le=180)
    style: str = Field(default="cinematic", min_length=2, max_length=40)


projects: dict[str, dict] = {}

@app.get("/")
def home():
    return {
        "message": "Welcome to Rahasya AI Studio!",
        "status": "Backend is running successfully"
    }

@app.get("/health")
def health_check():
    return {
        "status": "UP"
    }


@app.get("/api/projects")
def list_projects():
    return sorted(projects.values(), key=lambda item: item["created_at"], reverse=True)


@app.post("/api/projects", status_code=201)
def create_project(payload: VideoProjectCreate):
    project_id = str(uuid4())
    project = {
        "id": project_id,
        "title": payload.title,
        "script": payload.script,
        "duration": payload.duration,
        "style": payload.style,
        "status": "ready",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    projects[project_id] = project
    return project


@app.get("/api/projects/{project_id}")
def get_project(project_id: str):
    project = projects.get(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@app.delete("/api/projects/{project_id}", status_code=204)
def delete_project(project_id: str):
    project = projects.pop(project_id, None)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
