"""Run directly with --saved to verify an isolated copy of the shortest saved project."""
import io
import math
import shutil
import sqlite3
import subprocess
import sys
import time
import zipfile
from array import array
from pathlib import Path
from unittest.mock import patch

from test_api import BACKEND_DIR, TestClient, app, _tmp
from app.core.config import settings
from app.core.database import get_connection
from app.services.project_service import create_project, replace_project_scenes
from app.services.render_service import asset, run
from PIL import Image


def fixture(saved):
    ratio = "9:16"
    if saved:
        source = BACKEND_DIR / "data"
        db = sqlite3.connect((source / "rahasya.db").as_uri() + "?immutable=1", uri=True)
        db.row_factory = sqlite3.Row
        old = db.execute("SELECT * FROM projects ORDER BY duration LIMIT 1").fetchone()
        ratio = old["aspect_ratio"]
        drafts = db.execute("SELECT * FROM scenes WHERE project_id=? ORDER BY scene_index", (old["id"],)).fetchall()
        db.close()
        folder = source / "media" / old["id"]
    else:
        drafts = [dict(title="Test", narration="తెలుగు రహస్యం", mood="mystery",
                       visual_prompt="sky", duration=2.1, camera_motion=motion)
                  for motion in ("pan-right", "tilt-up")]

    pid = create_project(title="Offline test", script="A temporary storyboard", aspect_ratio=ratio)["id"]
    scenes = replace_project_scenes(pid, drafts)
    tmp = settings.media_dir / pid
    tmp.mkdir()
    prefix = f"/media/{pid}/"
    if saved:
        shutil.copyfile(folder / Path(old["audio_url"].split("?")[0]).name, tmp / "soundtrack.wav")
    else:
        run(tmp, "test music", "-f", "lavfi", "-i", "sine=frequency=125:duration=1", "soundtrack.wav")
    with get_connection() as conn:
        conn.execute("UPDATE projects SET audio_url=? WHERE id=?", (prefix+"soundtrack.wav", pid))
        for i, (scene, draft) in enumerate(zip(scenes, drafts)):
            image, voice = f"scene_{99-i}.png", f"voice_{99-i}.mp3"
            if saved:
                for key, dest in [("audio_url", voice), ("image_url", image)]:
                    shutil.copyfile(folder / Path(draft[key].split("?")[0]).name, tmp / dest)
            else:
                Image.new("RGB", (320, 320), ["red", "blue"][i]).save(tmp / image)
                run(tmp, "test tone", "-f", "lavfi", "-i", f"sine=frequency={451+i*230}:duration=1", voice)
            conn.execute("UPDATE scenes SET image_url=?,audio_url=? WHERE id=?",
                         (prefix+image+"?v=1", prefix+voice, scene["id"]))
    return pid, tmp, scenes


def check(saved=False):
    assert settings.db_path.parent == Path(_tmp.name) and settings.media_dir == Path(_tmp.name) / "media"
    with TestClient(app) as client, patch("httpx.HTTPTransport.handle_request", side_effect=AssertionError):
        pid, tmp, scenes = fixture(saved)
        base = "/api/projects/" + pid
        (tmp/"unused.mp3").touch()
        (tmp/"partial.mp4").touch()
        assert not asset(pid, "/media/"+pid+"/../secret.mp3", "mp3")

        cinematic = dict(motion="gentle", grade="moonlight", transition="dissolve",
                         transition_seconds=.6, dust=True, fog=True, vignette=True,
                         grain=True, light=True, whoosh=True)

        def export(**effects):
            response = client.post(base+"/render", json={"resolution":720 if saved else 360, "subtitles":True, **effects})
            assert response.status_code == 202, response.text
            for _ in range(2400):
                state = client.get(base+"/status").json()
                if state["status"] != "generating":
                    return state
                time.sleep(.25)
            raise AssertionError("Export timeout")

        state = export(**cinematic) if saved else export()
        assert state["video_url"] and state["progress"] == 100, state
        video = client.get(base+"/video")
        assert "attachment" in video.headers["content-disposition"]
        (tmp/"download.mp4").write_bytes(video.content)
        with zipfile.ZipFile(io.BytesIO(client.get(base+"/export").content)) as z:
            assert "media/voice_99.mp3" in z.namelist()
            assert not any("unused" in n or "partial" in n for n in z.namelist())

        def decode(path):
            return array("h", run(tmp, "decode", "-i", path, "-ar", "8000", "-ac", "1", "-f", "s16le", "-"))

        mixed = decode("download.mp4")
        elapsed = 0
        for i, scene in enumerate(scenes):
            offset = round(round(elapsed*24)*8000/24)
            original = decode(f"voice_{99-i}.mp3")
            # Compare the loudest second against the same window in decoded AAC.
            k = max(range(0, len(original), 8000), key=lambda j: sum(x*x for x in original[j:j+8000]))
            a = original[k:k+8000]
            b = mixed[offset+k:offset+k+len(a)]
            assert max(map(abs,b)) > 1000
            score = max(sum(x*y for x,y in zip(a[4:-4], b[d:])) for d in range(9))
            corr = score / math.sqrt(sum(x*x for x in a)*sum(y*y for y in b))
            print("Scene", i+1, "correlation", round(corr,3))
            assert corr > .75
            elapsed += scene["duration"]
        assert abs(len(mixed)/8000 - elapsed) < .06
        if not saved:
            assert 20 < max(map(abs, mixed[10000:14500])) < 1500
        info = subprocess.run([settings.ffmpeg_path, "-i", str(tmp/"download.mp4")], capture_output=True).stderr
        assert b"Video: h264" in info and b"Audio: aac" in info
        if not saved:
            assert b"360x640" in info
        frame = run(tmp, "frame", "-i", "download.mp4", "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-")
        if saved:
            assert b"1280x720" in info
            output = BACKEND_DIR/"data"/("verified-"+pid+".mp4")
            shutil.copyfile(tmp/"download.mp4", output)
            output.with_suffix(".png").write_bytes(frame)
            print(output)
        else:
            assert any(min(rgb)>180 for rgb in Image.open(io.BytesIO(frame)).convert("RGB").getdata())
        if not saved:
            ids = [s["id"] for s in scenes][::-1]
            assert client.post(base+"/scenes/reorder", json={"scene_ids":ids}).is_success
            assert client.get(base+"/video").status_code == 404
            assert export(**cinematic)["video_url"]
            reordered = client.get(base+"/video").content
            (tmp/"second.mp4").write_bytes(reordered)
            second = decode("second.mp4")
            # The second tone (681 Hz) should now come first.
            crossings = sum(x < 0 <= y for x, y in zip(second[:7200], second[1:7201]))
            assert 580 < crossings < 650, crossings
            def pixels(path):
                raw = run(tmp, "frames", "-i", path, "-vf", "scale=16:16", "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
                assert len(raw) == round(4.2*24)*768, len(raw)
                return [tuple(raw[i+408:i+411]) for i in range(0, len(raw), 768)]

            colors = pixels("second.mp4")
            assert colors[50][2] > colors[50][0], colors[50]
            assert min(colors[57][0], colors[57][2]) > 45, colors[57]
            assert colors[65][0] > colors[65][2], colors[65]
            assert export(transition="black", grade="amber", motion="dramatic")["video_url"]
            (tmp/"fade.mp4").write_bytes(client.get(base+"/video").content)
            fade = pixels("fade.mp4")
            assert max(fade[50]) < 12 and max(fade[40]) > 120
            for invalid in [{"transition_seconds":5}, {"grade":"bad"}, {"motion":"invalid"}]:
                assert client.post(base+"/render", json=invalid).status_code == 422
        (tmp/"voice_99.mp3").rename(tmp/"backup.mp3")
        failed = export()
        assert "Missing narration" in failed["error_message"] and not failed["video_url"]
        assert client.get(base+"/video").status_code == 404
        if not saved:
            assert client.post(base+"/render", json={"resolution":144}).status_code == 422
            assert client.patch(base+"/scenes/"+ids[0], json={"narration":"Edited narration"}).json()["audio_url"] is None
            (tmp/"scene_98.png").rename(tmp/"old.png")
            assert "missing its PNG" in export()["error_message"]
        print("Verified", len(mixed)/8000, "seconds")


if __name__ == "__main__":
    check("--saved" in sys.argv)
