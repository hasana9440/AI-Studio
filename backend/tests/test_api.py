from __future__ import annotations

import io
import os
import sys
import tempfile
import time
import zipfile
from pathlib import Path

# Isolate test database, media storage, and disable live external API calls during tests
_tmp = tempfile.TemporaryDirectory()
os.environ["DATA_DIR"] = _tmp.name
os.environ["MEDIA_DIR"] = str(Path(_tmp.name) / "media")
os.environ["DB_PATH"] = str(Path(_tmp.name) / "test.db")
os.environ["ELEVENLABS_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["POLLINATIONS_API_KEY"] = ""
os.environ["ENABLE_POLLINATIONS"] = "false"

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402


def run_all_tests() -> None:
    with TestClient(app) as client:
        # 1. Root & health
        r = client.get("/")
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "Backend is running successfully"

        r = client.get("/health")
        assert r.status_code == 200, r.text
        health = r.json()
        assert health["status"] == "UP"
        assert health["database"] == "connected"
        assert "capabilities" in health

        # 2. Presets & stats
        r = client.get("/api/presets")
        assert r.status_code == 200, r.text
        presets = r.json()
        assert len(presets["styles"]) == 4
        assert len(presets["templates"]) >= 3

        r = client.get("/api/stats")
        assert r.status_code == 200, r.text
        assert r.json()["total_projects"] == 0

        # 3. Script generator (Telugu & English) & scene preview
        r = client.post(
            "/api/scripts/generate",
            json={
                "topic": "గోల్కొండ రహస్య సొరంగం",
                "style": "dark",
                "duration": 60,
                "tone": "suspense",
                "language": "te",
            },
        )
        assert r.status_code == 200, r.text
        gen = r.json()
        assert gen["title"] and gen["script"]
        assert gen["estimated_scenes"] >= 3

        r = client.post(
            "/api/scripts/preview-scenes",
            json={"script": gen["script"], "duration": 60, "style": "dark"},
        )
        assert r.status_code == 200, r.text
        preview = r.json()
        assert len(preview) >= 3
        total_dur = sum(item["duration"] for item in preview)
        assert abs(total_dur - 60.0) < 0.5, f"Expected ~60s, got {total_dur}"

        # 4. Create project with auto_generate=True
        r = client.post(
            "/api/projects",
            json={
                "title": gen["title"],
                "script": gen["script"],
                "duration": 30,
                "style": "cinematic",
                "voice": "rahasya-deep",
                "aspect_ratio": "16:9",
                "language": "te",
                "auto_generate": True,
            },
        )
        assert r.status_code == 201, r.text
        project = r.json()
        pid = project["id"]

        # Wait for background generation pipeline to complete
        deadline = time.time() + 90.0
        status_data = None
        while time.time() < deadline:
            rs = client.get(f"/api/projects/{pid}/status")
            assert rs.status_code == 200, rs.text
            status_data = rs.json()
            if status_data["status"] in ("ready", "failed"):
                break
            time.sleep(0.25)

        assert status_data is not None and status_data["status"] == "ready", status_data
        assert status_data["progress"] == 100
        assert status_data["scene_count"] >= 3
        assert status_data["thumbnail_url"]
        assert status_data["audio_url"]

        # Verify generated media files are served over /media
        thumb_path = status_data["thumbnail_url"].split("?")[0]
        audio_path = status_data["audio_url"].split("?")[0]
        rm = client.get(thumb_path)
        assert rm.status_code == 200 and rm.headers["content-type"] == "image/png"
        assert len(rm.content) > 5000

        ra = client.get(audio_path)
        assert ra.status_code == 200
        assert len(ra.content) > 10000

        # 5. Project detail, search & filters
        rd = client.get(f"/api/projects/{pid}")
        assert rd.status_code == 200, rd.text
        detail = rd.json()
        if health["capabilities"]["tts_provider"] == "espeak-ng":
            for scene in detail["scenes"]:
                assert scene["audio_url"], detail["error_message"]
                audio = client.get(scene["audio_url"])
                assert audio.status_code == 200 and len(audio.content) > 3000
        from app.services.illustrations import subject
        assert [subject(line) for line in ("గ్రామంలో", "విత్తనం", "వానలను", "మొక్కగా పెరిగి")] == [
            "village", "seed", "rain", "tree"
        ]
        assert len(detail["scenes"]) >= 3
        assert "00:00:00,000 -->" in detail["captions_srt"]
        assert detail["latest_job"] is not None

        rl = client.get("/api/projects", params={"status": "ready"})
        assert rl.status_code == 200 and len(rl.json()) == 1

        # 6. Scene CRUD & reorder
        r_add = client.post(
            f"/api/projects/{pid}/scenes",
            json={
                "title": "తుది మలుపు",
                "narration": "ఆ తలుపు వెనుక ఒక అంతుచిక్కని రహస్యం వేచి ఉంది.",
                "mood": "reveal",
                "camera_motion": "slow-zoom-out",
                "duration": 6.0,
            },
        )
        assert r_add.status_code == 201, r_add.text
        new_scene = r_add.json()
        assert new_scene["image_url"]

        r_upd = client.patch(
            f"/api/projects/{pid}/scenes/{new_scene['id']}",
            json={"title": "చివరి మలుపు", "mood": "eerie", "regenerate_visual": True},
        )
        assert r_upd.status_code == 200, r_upd.text
        assert r_upd.json()["title"] == "చివరి మలుపు"
        assert r_upd.json()["mood"] == "eerie"

        r_regen = client.post(f"/api/projects/{pid}/scenes/{new_scene['id']}/regenerate")
        assert r_regen.status_code == 200, r_regen.text

        ids = [s["id"] for s in detail["scenes"]] + [new_scene["id"]]
        reversed_ids = list(reversed(ids))
        r_reord = client.post(
            f"/api/projects/{pid}/scenes/reorder",
            json={"scene_ids": reversed_ids},
        )
        assert r_reord.status_code == 200, r_reord.text
        assert [s["id"] for s in r_reord.json()] == reversed_ids

        r_del_scene = client.delete(f"/api/projects/{pid}/scenes/{new_scene['id']}")
        assert r_del_scene.status_code == 204

        # 7. SRT & ZIP export
        r_srt = client.get(f"/api/projects/{pid}/captions")
        assert r_srt.status_code == 200 and "-->" in r_srt.text

        r_zip = client.get(f"/api/projects/{pid}/export")
        assert r_zip.status_code == 200 and r_zip.headers["content-type"] == "application/zip"
        with zipfile.ZipFile(io.BytesIO(r_zip.content)) as zf:
            names = zf.namelist()
            assert "project.json" in names
            assert "script.txt" in names
            assert "captions.srt" in names
            assert any(n.startswith("media/scene_") and n.endswith(".png") for n in names)
            assert "media/soundtrack.wav" in names

        # 8. Duplicate & Update & Delete
        r_dup = client.post(f"/api/projects/{pid}/duplicate")
        assert r_dup.status_code == 201, r_dup.text
        dup_id = r_dup.json()["id"]
        assert dup_id != pid

        r_patch = client.patch(
            f"/api/projects/{dup_id}",
            json={
                "title": "Updated Mystery Title",
                "duration": 90,
                "style": "dark",
                "voice": "mystery-whisper",
                "aspect_ratio": "9:16",
                "language": "en",
            },
        )
        assert r_patch.status_code == 200, r_patch.text
        patched = r_patch.json()
        assert patched["title"] == "Updated Mystery Title"
        assert patched["duration"] == 90
        assert patched["style"] == "dark"
        assert patched["voice"] == "mystery-whisper"
        assert patched["aspect_ratio"] == "9:16"
        assert patched["language"] == "en"

        # 9. Verify optional ElevenLabs TTS & OpenAI image hooks with mocked HTTP
        from dataclasses import replace as dc_replace
        from PIL import Image
        import app.services.media_service as media_service

        fake_img_buf = io.BytesIO()
        Image.new("RGB", (64, 64), (20, 40, 80)).save(fake_img_buf, format="PNG")
        fake_png_bytes = fake_img_buf.getvalue()

        class _FakeResp:
            def __init__(self, content=b"", json_data=None, status_code=200):
                self.status_code = status_code
                self.content = content
                self._json = json_data or {}
                self.text = str(self._json)

            def raise_for_status(self):
                return None

            def json(self):
                return self._json

        class _FakeClient:
            def __init__(self, *args, **kwargs):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def post(self, url, **kwargs):
                if "elevenlabs" in url:
                    return _FakeResp(content=b"FAKE_MP3_AUDIO_BYTES")
                return _FakeResp(json_data={"data": [{"url": "https://example.test/frame.png"}]})

            def get(self, url, **kwargs):
                return _FakeResp(content=fake_png_bytes)

        orig_settings = media_service.settings
        orig_client = media_service.httpx.Client
        try:
            media_service.httpx.Client = _FakeClient
            media_service.settings = dc_replace(
                orig_settings,
                elevenlabs_api_key="test-key",
                openai_api_key="test-openai-key",
                enable_ai_images=True,
            )
            voice_out = media_service.synthesize_scene_voiceover(
                pid,
                {"scene_index": 0, "narration": "Test narration"},
                voice="rahasya-deep",
            )
            assert voice_out is not None and voice_out.is_file()
            assert voice_out.read_bytes() == b"FAKE_MP3_AUDIO_BYTES"

            ai_img_out = media_service._try_openai_scene_image(
                "A dark fort at midnight",
                "9:16",
                Path(_tmp.name) / "ai_test.png",
            )
            assert ai_img_out is not None and ai_img_out.is_file()
            with Image.open(ai_img_out) as im:
                assert im.size == (720, 1280), im.size

            # Verify Telugu -> English prompt builder produces zero Telugu characters
            from app.services.script_service import build_english_visual_prompt
            en_prompt = build_english_visual_prompt(
                "రాత్రి పన్నెండు గంటల వేళ, గోల్కొండ కోట సొరంగం లోపల టార్చ్ వెలుగు.",
                "eerie",
                "dark",
                0,
            )
            assert all(ord(c) < 128 for c in en_prompt), en_prompt
            assert "Golconda Fort" in en_prompt

            # Verify Pollinations retry fallback works cleanly on 503 -> 200
            fake_large_buf = io.BytesIO()
            Image.new("RGB", (640, 640), (30, 50, 90)).save(fake_large_buf, format="PNG")
            # Ensure > 5000 bytes check passes
            fake_large_bytes = fake_large_buf.getvalue()
            if len(fake_large_bytes) <= 5000:
                img_noise = Image.effect_noise((640, 640), 40).convert("RGB")
                fake_large_buf = io.BytesIO()
                img_noise.save(fake_large_buf, format="PNG")
                fake_large_bytes = fake_large_buf.getvalue()

            call_counter = {"n": 0}
            class _PollResp:
                def __init__(self, code, content=b"", ctype="image/png"):
                    self.status_code = code
                    self.content = content
                    self.headers = {"content-type": ctype}

            class _PollClient:
                def __init__(self, *args, **kwargs):
                    pass
                def __enter__(self):
                    return self
                def __exit__(self, *args):
                    return False
                def get(self, url, **kwargs):
                    call_counter["n"] += 1
                    if call_counter["n"] == 1:
                        return _PollResp(503, b'{"error":"busy"}', "application/json")
                    return _PollResp(200, fake_large_bytes, "image/png")

            media_service.httpx.Client = _PollClient
            media_service.settings = dc_replace(orig_settings, enable_pollinations=True, pollinations_api_key="")
            poll_out = media_service._try_pollinations_scene_image(
                en_prompt, "16:9", Path(_tmp.name) / "poll_test.png", seed=123
            )
            assert poll_out is not None and poll_out.is_file()
            assert call_counter["n"] == 2
            with Image.open(poll_out) as im:
                assert im.size == (1280, 720), im.size

            # Verify /api/providers/credits (unconfigured + ok + exhausted + missing_permissions)
            media_service.settings = dc_replace(orig_settings, elevenlabs_api_key="")
            r_cr_off = client.get("/api/providers/credits")
            assert r_cr_off.status_code == 200
            assert r_cr_off.json()["tts"]["status"] == "not_configured"

            class _CreditsResp:
                def __init__(self, code, data):
                    self.status_code = code
                    self._data = data
                    self.text = str(data)
                def json(self):
                    return self._data

            class _CreditsClient:
                next_resp = None
                def __init__(self, *args, **kwargs):
                    pass
                def __enter__(self):
                    return self
                def __exit__(self, *args):
                    return False
                def get(self, url, **kwargs):
                    return self.next_resp
                def post(self, url, **kwargs):
                    return self.next_resp

            media_service.httpx.Client = _CreditsClient
            media_service.settings = dc_replace(orig_settings, elevenlabs_api_key="test-key")

            _CreditsClient.next_resp = _CreditsResp(
                200, {"tier": "free", "character_count": 2500, "character_limit": 10000}
            )
            cr_ok = media_service.get_elevenlabs_credits(force_refresh=True)
            assert cr_ok["status"] == "ok" and cr_ok["remaining_characters"] == 7500

            _CreditsClient.next_resp = _CreditsResp(
                200, {"tier": "free", "character_count": 10000, "character_limit": 10000}
            )
            cr_ex = media_service.get_elevenlabs_credits(force_refresh=True)
            assert cr_ex["status"] == "exhausted" and cr_ex["remaining_characters"] == 0

            _CreditsClient.next_resp = _CreditsResp(
                401, {"detail": {"status": "missing_permissions", "message": "missing user_read"}}
            )
            cr_mp = media_service.get_elevenlabs_credits(force_refresh=True)
            assert cr_mp["status"] == "missing_permissions"

            # Verify synthesize_scene_voiceover_result parses quota_exceeded clearly
            _CreditsClient.next_resp = _CreditsResp(
                401, {"detail": {"status": "quota_exceeded", "message": "This request exceeds your quota"}}
            )
            p_none, tts_err = media_service.synthesize_scene_voiceover_result(
                pid, {"scene_index": 0, "narration": "Test"}
            )
            assert p_none is None and tts_err is not None
            assert tts_err["code"] == "quota_exceeded"
        finally:
            media_service.settings = orig_settings
            media_service.httpx.Client = orig_client

        assert client.get("/api/stats").json()["total_projects"] == 2

        assert client.delete(f"/api/projects/{dup_id}").status_code == 204
        assert client.delete(f"/api/projects/{pid}").status_code == 204
        assert client.get(f"/api/projects/{pid}").status_code == 404
        assert client.get("/api/stats").json()["total_projects"] == 0

    print("ALL BACKEND END-TO-END TESTS PASSED!")


if __name__ == "__main__":
    run_all_tests()
