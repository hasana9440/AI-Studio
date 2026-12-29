from __future__ import annotations

from fastapi import APIRouter

from app.models.schemas import (
    ScenePreviewItem,
    ScenePreviewRequest,
    ScriptGenerateRequest,
    ScriptGenerateResponse,
)
from app.services.script_service import generate_story_script, split_script_into_scenes

router = APIRouter()


@router.post("/generate", response_model=ScriptGenerateResponse)
def generate_script(payload: ScriptGenerateRequest):
    result = generate_story_script(
        topic=payload.topic,
        style=payload.style,
        duration=payload.duration,
        tone=payload.tone,
        language=payload.language,
    )
    return ScriptGenerateResponse(**result)


@router.post("/preview-scenes", response_model=list[ScenePreviewItem])
def preview_scenes(payload: ScenePreviewRequest):
    drafts = split_script_into_scenes(
        payload.script,
        target_duration=payload.duration,
        style=payload.style,
    )
    return [ScenePreviewItem(**item) for item in drafts]
