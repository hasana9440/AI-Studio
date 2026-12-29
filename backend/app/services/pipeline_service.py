from __future__ import annotations

import threading
import time
import traceback
from uuid import uuid4

from app.core.config import settings
from app.core.database import get_connection
from app.services.media_service import (
    measure_mp3_duration,
    render_scene_image,
    synthesize_ambient_audio,
    synthesize_scene_voiceover_result,
    try_compile_mp4,
)
from app.services.project_service import (
    get_project_detail,
    replace_project_scenes,
    utc_now_iso,
)
from app.services.script_service import build_srt_captions, split_script_into_scenes

_active_threads: dict[str, threading.Thread] = {}
_lock = threading.Lock()


def _update_progress(
    project_id: str,
    job_id: str,
    *,
    status: str,
    progress: int,
    stage: str,
    log_line: str = "",
    error_message: str | None = None,
    completed: bool = False,
) -> None:
    now = utc_now_iso()
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE projects
            SET status = ?, progress = ?, stage = ?, error_message = ?, updated_at = ?
            WHERE id = ?
            """,
            (status, progress, stage, error_message, now, project_id),
        )
        if completed:
            conn.execute(
                """
                UPDATE generation_jobs
                SET status = ?, progress = ?, stage = ?,
                    log = CASE WHEN ? != '' THEN log || ? || char(10) ELSE log END,
                    completed_at = ?
                WHERE id = ?
                """,
                (status, progress, stage, log_line, log_line, now, job_id),
            )
        else:
            conn.execute(
                """
                UPDATE generation_jobs
                SET status = ?, progress = ?, stage = ?,
                    log = CASE WHEN ? != '' THEN log || ? || char(10) ELSE log END
                WHERE id = ?
                """,
                (status, progress, stage, log_line, log_line, job_id),
            )


def run_generation_pipeline(
    project_id: str,
    *,
    rebuild_scenes: bool = False,
    visuals_only: bool = False,
) -> None:
    project = get_project_detail(project_id)
    if project is None:
        return

    job_id = str(uuid4())
    now = utc_now_iso()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO generation_jobs (id, project_id, status, progress, stage, log, started_at)
            VALUES (?, ?, 'generating', 5, 'analyzing_script', 'Starting Rahasya AI Studio pipeline...\n', ?)
            """,
            (job_id, project_id, now),
        )

    _update_progress(
        project_id,
        job_id,
        status="generating",
        progress=8,
        stage="analyzing_script",
        log_line="Analyzing script structure and pacing...",
    )

    try:
        scenes = project.get("scenes", [])
        if rebuild_scenes or not scenes:
            drafts = split_script_into_scenes(
                project["script"],
                target_duration=int(project["duration"]),
                style=project["style"],
            )
            scenes = replace_project_scenes(project_id, drafts)
            _update_progress(
                project_id,
                job_id,
                status="generating",
                progress=22,
                stage="generating_visuals",
                log_line=f"Created {len(scenes)} storyboard scenes.",
            )
        else:
            _update_progress(
                project_id,
                job_id,
                status="generating",
                progress=22,
                stage="generating_visuals",
                log_line=f"Using {len(scenes)} existing scenes.",
            )

        # Render storyboard frame PNGs
        total_scenes = max(1, len(scenes))
        thumbnail_url: str | None = None
        stamp = int(time.time() * 1000)

        for idx, scene in enumerate(scenes):
            # Pace anonymous Pollinations free-tier requests to avoid 429/503 throttling.
            if (
                idx > 0
                and settings.enable_pollinations
                and not settings.pollinations_api_key
                and not settings.openai_api_key
            ):
                time.sleep(5.5)
            out_path = render_scene_image(
                project_id,
                scene,
                style=project["style"],
                aspect_ratio=project["aspect_ratio"],
                project_title=project["title"],
            )
            image_url = f"/media/{project_id}/{out_path.name}?v={stamp}"
            if idx == 0:
                thumbnail_url = image_url
            with get_connection() as conn:
                conn.execute(
                    "UPDATE scenes SET image_url = ?, updated_at = ? WHERE id = ?",
                    (image_url, utc_now_iso(), scene["id"]),
                )
            pct = 22 + int(((idx + 1) / total_scenes) * 46)
            _update_progress(
                project_id,
                job_id,
                status="generating",
                progress=pct,
                stage="generating_visuals",
                log_line=f"Rendered visual frame for scene {idx + 1}/{total_scenes}.",
            )

        audio_url = project.get("audio_url")
        video_url = project.get("video_url")

        warning_message: str | None = None
        if not visuals_only:
            _update_progress(
                project_id,
                job_id,
                status="generating",
                progress=72,
                stage="synthesizing_audio",
                log_line="Synthesizing Telugu voiceover narration and mood-matched ambient soundtrack...",
            )
            voice_count = 0
            voice_skipped_reason: str | None = None
            updated_scenes: list[dict] = []
            for scene in scenes:
                scene_copy = dict(scene)
                if voice_skipped_reason is None:
                    voice_path, tts_err = synthesize_scene_voiceover_result(
                        project_id,
                        scene_copy,
                        voice=project.get("voice", "rahasya-deep"),
                        language=project.get("language", "te"),
                    )
                    if tts_err is not None:
                        warning_message = tts_err["message"]
                        if tts_err["code"] in ("quota_exceeded", "unauthorized"):
                            voice_skipped_reason = tts_err["message"]
                            _update_progress(
                                project_id,
                                job_id,
                                status="generating",
                                progress=76,
                                stage="synthesizing_audio",
                                log_line=f"WARNING: {tts_err['message']}",
                            )
                else:
                    voice_path = None

                if voice_path is not None:
                    voice_url = f"/media/{project_id}/{voice_path.name}?v={stamp}"
                    measured = measure_mp3_duration(voice_path)
                    # Sync scene duration to real spoken audio (+ 0.45s cinematic breath pause)
                    synced_duration = (
                        round(max(2.0, measured + 0.45), 1)
                        if measured is not None
                        else float(scene_copy["duration"])
                    )
                    scene_copy["duration"] = synced_duration
                    scene_copy["audio_url"] = voice_url
                    with get_connection() as conn:
                        conn.execute(
                            "UPDATE scenes SET audio_url = ?, duration = ?, updated_at = ? WHERE id = ?",
                            (voice_url, synced_duration, utc_now_iso(), scene_copy["id"]),
                        )
                    voice_count += 1
                updated_scenes.append(scene_copy)

            scenes = updated_scenes

            audio_path = synthesize_ambient_audio(
                project_id,
                scenes,
                voice=project.get("voice", "rahasya-deep"),
            )
            audio_url = f"/media/{project_id}/{audio_path.name}?v={stamp}"

            total_synced_dur = max(
                15,
                min(180, round(sum(float(s["duration"]) for s in scenes))),
            ) if scenes else int(project["duration"])

            _update_progress(
                project_id,
                job_id,
                status="generating",
                progress=86,
                stage="building_captions",
                log_line=(
                    f"Generated {voice_count}/{len(scenes)} voiceover clip(s) synced to {total_synced_dur}s. "
                    "Building synchronized SRT captions..."
                ),
            )
            srt = build_srt_captions(scenes)

            _update_progress(
                project_id,
                job_id,
                status="generating",
                progress=93,
                stage="assembling_video",
                log_line="Finalizing video output bundle...",
            )
            mp4_path = try_compile_mp4(
                project_id,
                scenes,
                audio_path,
                aspect_ratio=project.get("aspect_ratio", "16:9"),
            )
            if mp4_path is not None:
                video_url = f"/media/{project_id}/{mp4_path.name}?v={stamp}"
                finish_log = "MP4 video encoded successfully via ffmpeg."
            else:
                finish_log = (
                    f"Interactive storyboard player ready with {voice_count} synced voiceover clip(s)."
                )
        else:
            total_synced_dur = int(project["duration"])
            srt = build_srt_captions(scenes)
            finish_log = "Visual frames regenerated successfully."

        with get_connection() as conn:
            conn.execute(
                """
                UPDATE projects
                SET thumbnail_url = COALESCE(?, thumbnail_url),
                    audio_url = COALESCE(?, audio_url),
                    video_url = COALESCE(?, video_url),
                    duration = ?,
                    captions_srt = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    thumbnail_url,
                    audio_url,
                    video_url,
                    total_synced_dur,
                    srt,
                    utc_now_iso(),
                    project_id,
                ),
            )

        _update_progress(
            project_id,
            job_id,
            status="ready",
            progress=100,
            stage="complete",
            log_line=finish_log,
            error_message=warning_message,
            completed=True,
        )
    except Exception as exc:
        err = f"{type(exc).__name__}: {exc}"
        _update_progress(
            project_id,
            job_id,
            status="failed",
            progress=0,
            stage="failed",
            log_line=f"Pipeline failed: {err}\n{traceback.format_exc(limit=3)}",
            error_message=err,
            completed=True,
        )
    finally:
        with _lock:
            _active_threads.pop(project_id, None)


def start_generation_job(
    project_id: str,
    *,
    rebuild_scenes: bool = False,
    visuals_only: bool = False,
) -> bool:
    with _lock:
        existing = _active_threads.get(project_id)
        if existing is not None and existing.is_alive():
            return False

        # Immediately reflect generating status before thread runs.
        with get_connection() as conn:
            conn.execute(
                """
                UPDATE projects
                SET status = 'generating', progress = 5, stage = 'queued',
                    error_message = NULL, updated_at = ?
                WHERE id = ?
                """,
                (utc_now_iso(), project_id),
            )

        thread = threading.Thread(
            target=run_generation_pipeline,
            args=(project_id,),
            kwargs={"rebuild_scenes": rebuild_scenes, "visuals_only": visuals_only},
            daemon=True,
            name=f"rahasya-gen-{project_id[:8]}",
        )
        _active_threads[project_id] = thread
        thread.start()
        return True
