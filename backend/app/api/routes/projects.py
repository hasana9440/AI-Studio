from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Response

from app.models.schemas import (
    GenerateRequest,
    RenderRequest,
    ProjectCreate,
    ProjectDetailResponse,
    ProjectStatusResponse,
    ProjectSummaryResponse,
    ProjectUpdate,
    SceneCreate,
    SceneReorderRequest,
    SceneResponse,
    SceneUpdate,
)
from fastapi.responses import FileResponse
from app.services.render_service import asset
from app.services import project_service
from app.services.pipeline_service import start_generation_job

router = APIRouter()


@router.get("", response_model=list[ProjectSummaryResponse])
def list_projects(
    search: str | None = Query(default=None),
    status: str | None = Query(default=None),
    style: str | None = Query(default=None),
):
    return project_service.list_projects(search=search, status=status, style=style)


@router.post("", response_model=ProjectDetailResponse, status_code=201)
def create_project(payload: ProjectCreate):
    project = project_service.create_project(
        title=payload.title,
        script=payload.script,
        duration=payload.duration,
        style=payload.style,
        voice=payload.voice,
        aspect_ratio=payload.aspect_ratio,
        language=payload.language,
        initial_status="generating" if payload.auto_generate else "draft",
    )
    if payload.auto_generate:
        start_generation_job(project["id"], rebuild_scenes=True)
        refreshed = project_service.get_project_detail(project["id"])
        if refreshed is not None:
            return refreshed
    return project


@router.get("/{project_id}", response_model=ProjectDetailResponse)
def get_project(project_id: str):
    project = project_service.get_project_detail(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.patch("/{project_id}", response_model=ProjectDetailResponse)
def update_project(project_id: str, payload: ProjectUpdate):
    updated = project_service.update_project(project_id, payload.model_dump(exclude_unset=True))
    if updated is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return updated


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: str):
    deleted = project_service.delete_project(project_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Project not found")
    return Response(status_code=204)


@router.post("/{project_id}/duplicate", response_model=ProjectDetailResponse, status_code=201)
def duplicate_project(project_id: str):
    copy = project_service.duplicate_project(project_id)
    if copy is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return copy


@router.post("/{project_id}/generate", response_model=ProjectDetailResponse, status_code=202)
def generate_project(project_id: str, payload: GenerateRequest | None = None):
    project = project_service.get_project_detail(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    opts = payload or GenerateRequest()
    if opts.refresh_speech and (opts.rebuild_scenes or opts.visuals_only or not project["scenes"]):
        raise HTTPException(422, "Voice refresh needs saved scenes and no visual changes.")
    if not start_generation_job(
        project_id,
        rebuild_scenes=opts.rebuild_scenes,
        visuals_only=opts.visuals_only,
        refresh_speech=opts.refresh_speech,
    ):
        raise HTTPException(409, "This project already has a job running.")
    updated = project_service.get_project_detail(project_id)
    return updated  # type: ignore[return-value]


@router.post("/{project_id}/render", status_code=202)
def render_video(project_id: str, payload: RenderRequest):
    project = get_project(project_id)
    if not project["scenes"]:
        raise HTTPException(409, "Save storyboard scenes before exporting.")
    if not start_generation_job(project_id, options=payload):
        raise HTTPException(409, "An export or project job is already running. Try again when it finishes.")
    return get_project_status(project_id)


@router.get("/{project_id}/video")
def download_video(project_id: str):
    project = get_project(project_id)
    path = asset(project_id, project["video_url"], "mp4")
    if not path:
        raise HTTPException(404, "Export MP4 first.")
    return FileResponse(path, media_type="video/mp4", headers={
        "Content-Disposition": _attachment_header(project["title"], "mp4", project_id),
        "Cache-Control": "no-store",
    })


@router.get("/{project_id}/status", response_model=ProjectStatusResponse)
def get_project_status(project_id: str):
    status = project_service.get_project_status(project_id)
    if status is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return status


def _attachment_header(title: str, extension: str, fallback_id: str) -> str:
    ascii_name = "".join(
        ch if ch.isascii() and (ch.isalnum() or ch in ("-", "_")) else "_"
        for ch in title
    )
    ascii_name = "_".join(part for part in ascii_name.split("_") if part)
    fallback = f"{ascii_name or f'rahasya_{fallback_id[:8]}'}.{extension}"
    utf8_name = quote(f"{title.strip() or fallback_id[:8]}.{extension}", safe="-_.~")
    return f'attachment; filename="{fallback}"; filename*=UTF-8\'\'{utf8_name}'


@router.get("/{project_id}/captions")
def download_captions(project_id: str):
    project = project_service.get_project_detail(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    srt = project.get("captions_srt") or ""
    if not srt:
        raise HTTPException(status_code=404, detail="No captions generated yet")
    return Response(
        content=srt,
        media_type="application/x-subrip; charset=utf-8",
        headers={
            "Content-Disposition": _attachment_header(project["title"], "srt", project_id)
        },
    )


@router.get("/{project_id}/export")
def export_project_bundle(project_id: str):
    project = project_service.get_project_detail(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    result = project_service.build_project_export_zip(project_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Project not found")
    data, _filename = result
    return Response(
        content=data,
        media_type="application/zip",
        headers={
            "Content-Disposition": _attachment_header(
                f"{project['title']}_bundle", "zip", project_id
            )
        },
    )


@router.post("/{project_id}/scenes", response_model=SceneResponse, status_code=201)
def create_scene(project_id: str, payload: SceneCreate):
    scene = project_service.add_scene(project_id, payload.model_dump())
    if scene is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return scene


@router.post("/{project_id}/scenes/reorder", response_model=list[SceneResponse])
def reorder_scenes(project_id: str, payload: SceneReorderRequest):
    scenes = project_service.reorder_scenes(project_id, payload.scene_ids)
    if scenes is None:
        raise HTTPException(status_code=404, detail="Project or scenes not found")
    return scenes


@router.patch("/{project_id}/scenes/{scene_id}", response_model=SceneResponse)
def update_scene(project_id: str, scene_id: str, payload: SceneUpdate):
    scene = project_service.update_scene(
        project_id,
        scene_id,
        payload.model_dump(exclude_unset=True),
    )
    if scene is None:
        raise HTTPException(status_code=404, detail="Scene not found")
    return scene


@router.delete("/{project_id}/scenes/{scene_id}", status_code=204)
def delete_scene(project_id: str, scene_id: str):
    deleted = project_service.delete_scene(project_id, scene_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Scene not found")
    return Response(status_code=204)


@router.post("/{project_id}/scenes/{scene_id}/regenerate", response_model=SceneResponse)
def regenerate_scene_visual(project_id: str, scene_id: str):
    scene = project_service.update_scene(
        project_id,
        scene_id,
        {"regenerate_visual": True},
    )
    if scene is None:
        raise HTTPException(status_code=404, detail="Scene not found")
    return scene
