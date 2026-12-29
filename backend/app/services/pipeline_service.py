from __future__ import annotations

import threading
import time
import traceback
from uuid import uuid4

from app.models.schemas import RenderRequest
from app.services.render_service import asset, render, RenderError
from app.services.local_voice import offline_voice
from app.services import telugu_voice
from app.core.config import settings
from app.core.database import get_connection
from app.services.media_service import (
    measure_mp3_duration,
    render_scene_image,
    synthesize_ambient_audio,
    synthesize_scene_voiceover_result,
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
    job_failed: bool = False,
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
                ("failed" if job_failed else status, progress, stage, log_line, log_line, now, job_id),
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
    refresh_speech: bool = False,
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

        for idx, scene in enumerate([] if refresh_speech else scenes):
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
                {**scene, "story_context": project["script"]},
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
        video_url = None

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
            local_count = 0
            neural = {}
            if project["language"] == "te" and (refresh_speech or not settings.elevenlabs_api_key):
                pending = [s for s in scenes if refresh_speech or not asset(project_id, s.get("audio_url"), "mp3")]
                neural = telugu_voice.generate(settings.media_dir / project_id, pending, settings.ffmpeg_path)
            if refresh_speech and len(neural) != len(scenes):
                raise ValueError("Neural voice unavailable for one or more scenes. Existing clips retained. Check Telugu text and local model.")
            voice_skipped_reason: str | None = None
            updated_scenes: list[dict] = []
            for scene in scenes:
                scene_copy = dict(scene)
                if not refresh_speech and asset(project_id, scene.get("audio_url"), "mp3"):
                    updated_scenes.append(scene_copy)
                    voice_count += 1
                    continue
                if scene["id"] in neural:
                    voice_path = neural[scene["id"]]
                elif voice_skipped_reason is None:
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

                if voice_path is None:
                    voice_path = offline_voice(settings.media_dir / project_id, scene_copy,
                                               project["language"], settings.ffmpeg_path)
                    if voice_path:
                        local_count += 1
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
            if voice_count < len(scenes):
                warning_message = (f"Missing speech in {len(scenes)-voice_count} scene(s). "
                                   "Check FFmpeg and espeakng-loader, then regenerate.")
            elif local_count and warning_message:
                warning_message = "Online voice unavailable. Used offline eSpeak NG."
            elif local_count and project["language"] == "te":
                warning_message = f"{local_count} scene(s) used basic eSpeak speech. Preview before exporting."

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
                    f"Ready {voice_count}/{len(scenes)} voice clips ({len(neural)} Tiny-Voca, {local_count} eSpeak NG) synced to {total_synced_dur}s. "
                    "Building synchronized SRT captions..."
                ),
            )
            srt = build_srt_captions(scenes)

            finish_log = f"Storyboard ready with {voice_count} voice clips. Use Export MP4."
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
                    video_url = ?,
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


def _export(project_id: str, options: RenderRequest):
    job_id = str(uuid4())

    def progress(percent, stage):
        _update_progress(project_id, job_id, status="generating", progress=percent,
                         stage=stage, log_line=stage.replace("_", " "))

    try:
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO generation_jobs (id, project_id, status, progress, stage, log, started_at)
                   VALUES (?, ?, 'generating', 5, 'render_queued', 'Offline MP4 export', ?)""",
                (job_id, project_id, utc_now_iso()),
            )
        project = get_project_detail(project_id)
        url, missing = render(project, options, progress)
        warning = "Silent scenes " + ", ".join(missing) if missing else None
        with get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            current = conn.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
            current_scenes = conn.execute(
                "SELECT * FROM scenes WHERE project_id=? ORDER BY scene_index", (project_id,)
            ).fetchall()
            if (not current or any(current[k] != project[k] for k in
                                   ("script", "aspect_ratio", "audio_url", "duration"))
                    or [dict(row) for row in current_scenes] != project["scenes"]):
                raise RenderError("Storyboard changed during export. Export again.")
            conn.execute("UPDATE projects SET video_url=?, captions_srt=? WHERE id=?",
                         (url, build_srt_captions(project["scenes"]), project_id))
        _update_progress(project_id, job_id, status="ready", progress=100,
                         stage="render_complete", log_line="MP4 ready", completed=True,
                         error_message=warning)
    except Exception as exc:
        message = str(exc) if isinstance(exc, RenderError) else "Check available disk space and media permissions."
        _update_progress(project_id, job_id, status="ready", progress=0,
                         stage="render_failed", log_line=message, completed=True, job_failed=True,
                         error_message="MP4 unavailable. " + message)
    finally:
        with _lock:
            _active_threads.pop(project_id, None)


def start_generation_job(
    project_id: str,
    *,
    rebuild_scenes: bool = False,
    visuals_only: bool = False,
    refresh_speech: bool = False,
    options: RenderRequest | None = None,
) -> bool:
    with _lock:
        existing = _active_threads.get(project_id)
        if options and any(t.is_alive() and t.name.startswith("mp4-") for t in _active_threads.values()):
            return False
        if existing is not None and existing.is_alive():
            return False

        # Immediately reflect generating status before thread runs.
        with get_connection() as conn:
            conn.execute(
                """
                UPDATE projects
                SET status = 'generating', progress = 5, stage = ?, video_url = NULL,
                    error_message = NULL, updated_at = ?
                WHERE id = ?
                """,
                ("render_queued" if options else "queued", utc_now_iso(), project_id),
            )

        thread = threading.Thread(
            target=_export if options else run_generation_pipeline,
            args=(project_id,),
            kwargs={"options": options} if options else {"rebuild_scenes": rebuild_scenes, "visuals_only": visuals_only,
                                                        "refresh_speech": refresh_speech},
            daemon=True,
            name=f"mp4-{project_id[:8]}" if options else f"rahasya-gen-{project_id[:8]}",
        )
        _active_threads[project_id] = thread
        thread.start()
        return True
