from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime, timezone
from app.services.render_service import asset
from typing import Any
from uuid import uuid4

from app.core.database import get_connection
from app.services.media_service import delete_project_media, render_scene_image
from app.services.script_service import build_srt_captions


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _row_to_dict(row: Any) -> dict[str, Any]:
    return dict(row) if row is not None else {}


def _hide_missing_video(item: dict[str, Any]) -> dict[str, Any]:
    if item.get("video_url") and not asset(item["id"], item["video_url"], "mp4"):
        item["video_url"] = None
    return item


def list_projects(
    search: str | None = None,
    status: str | None = None,
    style: str | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    if search:
        pattern = f"%{search.strip()}%"
        clauses.append("(p.title LIKE ? OR p.script LIKE ?)")
        params.extend([pattern, pattern])
    if status and status != "all":
        clauses.append("p.status = ?")
        params.append(status)
    if style and style != "all":
        clauses.append("p.style = ?")
        params.append(style)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"""
        SELECT p.*, COUNT(s.id) AS scene_count
        FROM projects p
        LEFT JOIN scenes s ON s.project_id = p.id
        {where_sql}
        GROUP BY p.id
        ORDER BY p.created_at DESC
    """
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    result = []
    for row in rows:
        item = _row_to_dict(row)
        item.pop("captions_srt", None)
        result.append(_hide_missing_video(item))
    return result


def get_project_detail(project_id: str) -> dict[str, Any] | None:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if row is None:
            return None
        project = _row_to_dict(row)
        scene_rows = conn.execute(
            "SELECT * FROM scenes WHERE project_id = ? ORDER BY scene_index ASC",
            (project_id,),
        ).fetchall()
        scenes = [_row_to_dict(s) for s in scene_rows]
        job_row = conn.execute(
            "SELECT * FROM generation_jobs WHERE project_id = ? ORDER BY started_at DESC LIMIT 1",
            (project_id,),
        ).fetchone()
        project["scenes"] = scenes
        project["scene_count"] = len(scenes)
        project["latest_job"] = _row_to_dict(job_row) if job_row else None
        return _hide_missing_video(project)


def get_project_status(project_id: str) -> dict[str, Any] | None:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT p.id, p.status, p.progress, p.stage, p.error_message,
                   p.video_url, p.audio_url, p.thumbnail_url, p.updated_at,
                   COUNT(s.id) AS scene_count
            FROM projects p
            LEFT JOIN scenes s ON s.project_id = p.id
            WHERE p.id = ?
            GROUP BY p.id
            """,
            (project_id,),
        ).fetchone()
    return _hide_missing_video(_row_to_dict(row)) if row else None


def create_project(
    *,
    title: str,
    script: str,
    duration: int = 60,
    style: str = "cinematic",
    voice: str = "rahasya-deep",
    aspect_ratio: str = "16:9",
    language: str = "te",
    initial_status: str = "draft",
) -> dict[str, Any]:
    project_id = str(uuid4())
    now = utc_now_iso()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO projects (
                id, title, script, duration, style, voice, aspect_ratio, language,
                status, progress, stage, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'idle', ?, ?)
            """,
            (
                project_id,
                title.strip(),
                script.strip(),
                duration,
                style,
                voice,
                aspect_ratio,
                language,
                initial_status,
                now,
                now,
            ),
        )
    return get_project_detail(project_id)  # type: ignore[return-value]


def update_project(project_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
    allowed = {"title", "script", "duration", "style", "voice", "aspect_ratio", "language"}
    filtered = {k: v for k, v in updates.items() if k in allowed and v is not None}
    if not filtered:
        return get_project_detail(project_id)

    filtered["video_url"] = None
    filtered["updated_at"] = utc_now_iso()
    set_clause = ", ".join(f"{k} = ?" for k in filtered)
    values = list(filtered.values()) + [project_id]

    with get_connection() as conn:
        cursor = conn.execute(f"UPDATE projects SET {set_clause} WHERE id = ?", values)
        if cursor.rowcount == 0:
            return None

    return get_project_detail(project_id)


def delete_project(project_id: str) -> bool:
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        deleted = cursor.rowcount > 0
    if deleted:
        delete_project_media(project_id)
    return deleted


def duplicate_project(project_id: str) -> dict[str, Any] | None:
    original = get_project_detail(project_id)
    if original is None:
        return None

    new_id = str(uuid4())
    now = utc_now_iso()
    new_title = f"{original['title']} (Copy)"[:120]

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO projects (
                id, title, script, duration, style, voice, aspect_ratio, language,
                status, progress, stage, captions_srt, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'draft', 0, 'idle', ?, ?, ?)
            """,
            (
                new_id,
                new_title,
                original["script"],
                original["duration"],
                original["style"],
                original["voice"],
                original["aspect_ratio"],
                original["language"],
                original.get("captions_srt", ""),
                now,
                now,
            ),
        )
        for scene in original.get("scenes", []):
            conn.execute(
                """
                INSERT INTO scenes (
                    id, project_id, scene_index, title, narration, visual_prompt,
                    camera_motion, mood, duration, image_url, audio_url, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?, ?)
                """,
                (
                    str(uuid4()),
                    new_id,
                    scene["scene_index"],
                    scene["title"],
                    scene["narration"],
                    scene["visual_prompt"],
                    scene["camera_motion"],
                    scene["mood"],
                    scene["duration"],
                    now,
                    now,
                ),
            )

    return get_project_detail(new_id)


def _refresh_project_captions(conn: Any, project_id: str) -> None:
    rows = conn.execute(
        "SELECT * FROM scenes WHERE project_id = ? ORDER BY scene_index ASC",
        (project_id,),
    ).fetchall()
    scenes = [_row_to_dict(r) for r in rows]
    srt = build_srt_captions(scenes)
    total_dur = max(15, min(180, round(sum(float(s["duration"]) for s in scenes)))) if scenes else None
    if total_dur is not None:
        conn.execute(
            "UPDATE projects SET video_url = NULL, captions_srt = ?, duration = ?, updated_at = ? WHERE id = ?",
            (srt, total_dur, utc_now_iso(), project_id),
        )
    else:
        conn.execute(
            "UPDATE projects SET video_url = NULL, captions_srt = ?, updated_at = ? WHERE id = ?",
            (srt, utc_now_iso(), project_id),
        )


def replace_project_scenes(project_id: str, scene_drafts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    now = utc_now_iso()
    with get_connection() as conn:
        conn.execute("DELETE FROM scenes WHERE project_id = ?", (project_id,))
        for idx, draft in enumerate(scene_drafts):
            conn.execute(
                """
                INSERT INTO scenes (
                    id, project_id, scene_index, title, narration, visual_prompt,
                    camera_motion, mood, duration, image_url, audio_url, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?, ?)
                """,
                (
                    str(uuid4()),
                    project_id,
                    idx,
                    draft["title"],
                    draft["narration"],
                    draft["visual_prompt"],
                    draft["camera_motion"],
                    draft["mood"],
                    float(draft["duration"]),
                    now,
                    now,
                ),
            )
        rows = conn.execute(
            "SELECT * FROM scenes WHERE project_id = ? ORDER BY scene_index ASC",
            (project_id,),
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


def add_scene(project_id: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    project = get_project_detail(project_id)
    if project is None:
        return None
    next_index = len(project["scenes"])
    scene_id = str(uuid4())
    now = utc_now_iso()
    visual_prompt = payload.get("visual_prompt") or (
        f"Scene {next_index + 1} ({payload.get('mood', 'mystery')}): {payload['narration'][:140]}"
    )

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO scenes (
                id, project_id, scene_index, title, narration, visual_prompt,
                camera_motion, mood, duration, image_url, audio_url, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?, ?)
            """,
            (
                scene_id,
                project_id,
                next_index,
                payload["title"].strip(),
                payload["narration"].strip(),
                visual_prompt,
                payload.get("camera_motion", "slow-zoom-in"),
                payload.get("mood", "mystery"),
                float(payload.get("duration", 8.0)),
                now,
                now,
            ),
        )
        _refresh_project_captions(conn, project_id)
        row = conn.execute("SELECT * FROM scenes WHERE id = ?", (scene_id,)).fetchone()

    scene = _row_to_dict(row)
    # Immediately render visual frame so new scene looks ready in the storyboard.
    out_path = render_scene_image(
        project_id,
        scene,
        style=project["style"],
        aspect_ratio=project["aspect_ratio"],
        project_title=project["title"],
    )
    image_url = f"/media/{project_id}/{out_path.name}?v={int(datetime.now().timestamp())}"
    with get_connection() as conn:
        conn.execute("UPDATE scenes SET image_url = ? WHERE id = ?", (image_url, scene_id))
        updated_row = conn.execute("SELECT * FROM scenes WHERE id = ?", (scene_id,)).fetchone()
    return _row_to_dict(updated_row)


def update_scene(project_id: str, scene_id: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    project = get_project_detail(project_id)
    if project is None:
        return None
    regenerate_visual = bool(payload.pop("regenerate_visual", False))
    allowed = {"title", "narration", "visual_prompt", "camera_motion", "mood", "duration"}
    filtered = {k: v for k, v in payload.items() if k in allowed and v is not None}
    if filtered:
        original = next((s for s in project["scenes"] if s["id"] == scene_id), None)
        if original and filtered.get("narration", original["narration"]) != original["narration"]:
            filtered["audio_url"] = None
        filtered["updated_at"] = utc_now_iso()
        set_clause = ", ".join(f"{k} = ?" for k in filtered)
        values = list(filtered.values()) + [scene_id, project_id]
        with get_connection() as conn:
            cursor = conn.execute(
                f"UPDATE scenes SET {set_clause} WHERE id = ? AND project_id = ?",
                values,
            )
            if cursor.rowcount == 0:
                return None
            _refresh_project_captions(conn, project_id)
            row = conn.execute(
                "SELECT * FROM scenes WHERE id = ? AND project_id = ?",
                (scene_id, project_id),
            ).fetchone()
    else:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM scenes WHERE id = ? AND project_id = ?",
                (scene_id, project_id),
            ).fetchone()
            if row is None:
                return None

    scene = _row_to_dict(row)
    if regenerate_visual:
        out_path = render_scene_image(
            project_id,
            scene,
            style=project["style"],
            aspect_ratio=project["aspect_ratio"],
            project_title=project["title"],
        )
        image_url = f"/media/{project_id}/{out_path.name}?v={int(datetime.now().timestamp() * 1000)}"
        with get_connection() as conn:
            conn.execute(
                "UPDATE scenes SET image_url = ?, updated_at = ? WHERE id = ?",
                (image_url, utc_now_iso(), scene_id),
            )
            conn.execute("UPDATE projects SET video_url=NULL WHERE id=?", (project_id,))
            if scene["scene_index"] == 0:
                conn.execute(
                    "UPDATE projects SET thumbnail_url = ?, updated_at = ? WHERE id = ?",
                    (image_url, utc_now_iso(), project_id),
                )
            row = conn.execute("SELECT * FROM scenes WHERE id = ?", (scene_id,)).fetchone()
        scene = _row_to_dict(row)

    return scene


def delete_scene(project_id: str, scene_id: str) -> bool:
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM scenes WHERE id = ? AND project_id = ?",
            (scene_id, project_id),
        )
        if cursor.rowcount == 0:
            return False
        remaining = conn.execute(
            "SELECT id FROM scenes WHERE project_id = ? ORDER BY scene_index ASC",
            (project_id,),
        ).fetchall()
        now = utc_now_iso()
        for idx, row in enumerate(remaining):
            conn.execute(
                "UPDATE scenes SET scene_index = ?, updated_at = ? WHERE id = ?",
                (idx, now, row["id"]),
            )
        _refresh_project_captions(conn, project_id)
    return True


def reorder_scenes(project_id: str, scene_ids: list[str]) -> list[dict[str, Any]] | None:
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM scenes WHERE project_id = ? ORDER BY scene_index ASC",
            (project_id,),
        ).fetchall()
        if not existing:
            return None
        existing_ids = [r["id"] for r in existing]
        ordered = [sid for sid in scene_ids if sid in existing_ids]
        for sid in existing_ids:
            if sid not in ordered:
                ordered.append(sid)
        now = utc_now_iso()
        for idx, sid in enumerate(ordered):
            conn.execute(
                "UPDATE scenes SET scene_index = ?, updated_at = ? WHERE id = ? AND project_id = ?",
                (idx, now, sid, project_id),
            )
        _refresh_project_captions(conn, project_id)
        rows = conn.execute(
            "SELECT * FROM scenes WHERE project_id = ? ORDER BY scene_index ASC",
            (project_id,),
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


def get_stats() -> dict[str, int]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT status, COUNT(*) AS count, COALESCE(SUM(duration), 0) AS total_duration
            FROM projects
            GROUP BY status
            """
        ).fetchall()
        scene_count_row = conn.execute("SELECT COUNT(*) AS total FROM scenes").fetchone()

    counts = {r["status"]: r["count"] for r in rows}
    total_duration = sum(int(r["total_duration"]) for r in rows)
    total_projects = sum(counts.values())
    return {
        "total_projects": total_projects,
        "ready_projects": counts.get("ready", 0),
        "generating_projects": counts.get("generating", 0),
        "draft_projects": counts.get("draft", 0),
        "failed_projects": counts.get("failed", 0),
        "total_scenes": int(scene_count_row["total"]) if scene_count_row else 0,
        "total_duration_seconds": total_duration,
    }


def build_project_export_zip(project_id: str) -> tuple[bytes, str] | None:
    project = get_project_detail(project_id)
    if project is None:
        return None

    project.pop("latest_job", None)
    project.pop("error_message", None)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "project.json",
            json.dumps(project, ensure_ascii=False, indent=2),
        )
        zf.writestr("script.txt", project["script"])
        if project.get("captions_srt"):
            zf.writestr("captions.srt", project["captions_srt"])

        refs = [(project.get("audio_url"), "wav"), (project.get("video_url"), "mp4")]
        for scene in project["scenes"]:
            refs.extend([(scene["image_url"], "png"), (scene["audio_url"], "mp3")])
        for url, ext in dict.fromkeys(refs):
            path = asset(project_id, url, ext)
            if path:
                zf.write(path, arcname=f"media/{path.name}")

    ascii_name = "".join(
        ch if ch.isascii() and (ch.isalnum() or ch in ("-", "_")) else "_"
        for ch in project["title"]
    )
    ascii_name = "_".join(part for part in ascii_name.split("_") if part)
    safe_name = ascii_name or f"rahasya_{project_id[:8]}"
    return buffer.getvalue(), f"{safe_name}_bundle.zip"
