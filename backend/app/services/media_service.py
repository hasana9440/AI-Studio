from __future__ import annotations

import hashlib
import io
import math
import random
import shutil
import struct
import subprocess
import time
import wave
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

from app.core.config import settings
from app.services.script_service import build_english_visual_prompt

HAS_RAQM = bool(features.check("raqm"))

ASPECT_DIMENSIONS: dict[str, tuple[int, int]] = {
    "16:9": (1280, 720),
    "9:16": (720, 1280),
    "1:1": (1080, 1080),
}

# Color palettes: (top_rgb, bottom_rgb, glow_rgb, accent_rgb, horizon_rgb)
STYLE_PALETTES: dict[str, dict[str, tuple[tuple[int, int, int], ...]]] = {
    "cinematic": {
        "mystery": ((18, 20, 32), (46, 26, 22), (255, 118, 72), (255, 92, 53), (12, 13, 20)),
        "tension": ((28, 12, 16), (68, 24, 18), (255, 86, 56), (255, 122, 72), (16, 8, 12)),
        "reveal": ((20, 22, 34), (70, 42, 22), (255, 182, 92), (255, 148, 66), (14, 15, 22)),
        "dramatic": ((24, 16, 28), (64, 30, 28), (255, 108, 62), (255, 158, 92), (12, 10, 18)),
        "eerie": ((12, 22, 28), (22, 42, 44), (96, 210, 184), (255, 118, 72), (8, 14, 18)),
        "calm": ((18, 28, 44), (44, 52, 72), (255, 186, 124), (255, 138, 92), (12, 18, 28)),
    },
    "documentary": {
        "mystery": ((18, 26, 36), (34, 48, 62), (112, 174, 232), (96, 165, 250), (10, 16, 24)),
        "tension": ((26, 24, 30), (54, 40, 42), (220, 130, 96), (245, 158, 11), (14, 14, 18)),
        "reveal": ((18, 30, 42), (46, 68, 86), (148, 206, 248), (56, 189, 248), (12, 20, 28)),
        "dramatic": ((20, 24, 34), (48, 52, 66), (168, 194, 222), (96, 165, 250), (12, 14, 22)),
        "eerie": ((16, 26, 30), (32, 48, 52), (112, 186, 178), (45, 212, 191), (10, 16, 18)),
        "calm": ((22, 34, 46), (52, 74, 92), (186, 214, 238), (96, 165, 250), (14, 22, 30)),
    },
    "dark": {
        "mystery": ((8, 9, 16), (26, 20, 44), (144, 108, 255), (167, 139, 250), (6, 6, 12)),
        "tension": ((14, 8, 16), (44, 14, 32), (218, 68, 116), (244, 63, 94), (8, 5, 10)),
        "reveal": ((10, 12, 22), (32, 28, 58), (168, 146, 255), (192, 132, 252), (6, 8, 14)),
        "dramatic": ((12, 8, 20), (38, 18, 48), (168, 85, 247), (255, 92, 53), (6, 5, 12)),
        "eerie": ((6, 14, 18), (16, 34, 42), (76, 196, 188), (139, 92, 246), (4, 8, 12)),
        "calm": ((10, 14, 26), (26, 34, 58), (124, 152, 232), (129, 140, 248), (6, 8, 16)),
    },
    "animated": {
        "mystery": ((24, 22, 52), (68, 42, 86), (255, 164, 118), (52, 211, 153), (14, 14, 34)),
        "tension": ((38, 20, 46), (96, 38, 68), (255, 116, 92), (251, 146, 60), (22, 12, 28)),
        "reveal": ((18, 44, 52), (44, 86, 82), (132, 242, 198), (52, 211, 153), (12, 26, 32)),
        "dramatic": ((30, 24, 62), (92, 48, 86), (255, 142, 92), (244, 114, 182), (18, 14, 38)),
        "eerie": ((14, 34, 48), (28, 68, 76), (96, 232, 212), (45, 212, 191), (8, 22, 30)),
        "calm": ((24, 46, 68), (58, 94, 116), (252, 211, 141), (52, 211, 153), (14, 28, 44)),
    },
}

_MOOD_AUDIO_FREQ: dict[str, tuple[float, float, float]] = {
    "mystery": (130.81, 196.00, 311.13),   # C3, G3, Eb4 (audible mystery minor chord)
    "eerie": (110.00, 164.81, 233.08),     # A2, E3, Bb3 (tense cinematic shimmer)
    "tension": (146.83, 220.00, 293.66),   # D3, A3, D4 (driving suspense pulse)
    "reveal": (164.81, 246.94, 329.63),    # E3, B3, E4 (open luminous resolve)
    "dramatic": (123.47, 185.00, 246.94),  # B2, F#3, B3 (rich resonant power)
    "calm": (146.83, 220.00, 369.99),      # D3, A3, F#4 (warm nocturnal chord)
}

_FONT_CANDIDATES_TELUGU = [
    r"C:\Windows\Fonts\NirmalaB.ttf",
    r"C:\Windows\Fonts\Nirmala.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansTelugu-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

_FONT_CANDIDATES_UI = [
    r"C:\Windows\Fonts\georgiab.ttf",
    r"C:\Windows\Fonts\georgia.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def _load_font(size: int, telugu: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = _FONT_CANDIDATES_TELUGU + _FONT_CANDIDATES_UI if telugu else _FONT_CANDIDATES_UI
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines[:3]


def _draw_silhouette_scene(
    draw: ImageDraw.ImageDraw,
    width: int,
    height: int,
    horizon_rgb: tuple[int, int, int],
    accent_rgb: tuple[int, int, int],
    rng: random.Random,
    scene_index: int,
) -> None:
    horizon_y = int(height * rng.uniform(0.62, 0.72))

    # Distant rolling mountain ridge
    ridge_points = [(0, height)]
    steps = 12
    for i in range(steps + 1):
        x = int((i / steps) * width)
        y = horizon_y - rng.randint(15, int(height * 0.14))
        ridge_points.append((x, y))
    ridge_points.append((width, height))
    distant_color = tuple(min(255, c + 14) for c in horizon_rgb)
    draw.polygon(ridge_points, fill=distant_color)

    # Architectural mystery silhouette based on scene_index variety
    motif = scene_index % 4
    mid_x = int(width * rng.uniform(0.32, 0.68))

    if motif == 0:
        # Ancient fort ramparts / towers
        base_w = int(width * 0.42)
        left = mid_x - base_w // 2
        right = mid_x + base_w // 2
        wall_top = horizon_y - int(height * 0.11)
        draw.rectangle([left, wall_top, right, height], fill=horizon_rgb)
        for tx in range(left, right - 24, max(38, base_w // 7)):
            draw.rectangle([tx, wall_top - 22, tx + 24, wall_top + 4], fill=horizon_rgb)
        # Central arched gateway with faint warm glow
        arch_w = max(36, int(width * 0.05))
        arch_h = int(height * 0.09)
        draw.rectangle([mid_x - arch_w // 2, horizon_y - arch_h // 2, mid_x + arch_w // 2, horizon_y + 30], fill=accent_rgb)
    elif motif == 1:
        # Hilltop temple spire silhouette
        spire_base = int(width * 0.18)
        spire_top = horizon_y - int(height * 0.25)
        tiers = 5
        for tier in range(tiers):
            ratio = tier / tiers
            tw = int(spire_base * (1 - ratio * 0.68))
            ty = int(horizon_y - ratio * (horizon_y - spire_top))
            th = int((horizon_y - spire_top) / tiers) + 4
            draw.rectangle([mid_x - tw // 2, ty - th, mid_x + tw // 2, ty], fill=horizon_rgb)
        draw.ellipse([mid_x - 10, spire_top - 20, mid_x + 10, spire_top], fill=accent_rgb)
    elif motif == 2:
        # Coastal lighthouse with beam
        tower_w = max(24, int(width * 0.036))
        tower_top = horizon_y - int(height * 0.24)
        poly = [
            (mid_x - tower_w, horizon_y + 10),
            (mid_x - tower_w // 2, tower_top),
            (mid_x + tower_w // 2, tower_top),
            (mid_x + tower_w, horizon_y + 10),
        ]
        draw.polygon(poly, fill=horizon_rgb)
        draw.ellipse([mid_x - 10, tower_top - 10, mid_x + 10, tower_top + 10], fill=accent_rgb)
    else:
        # Ancient arch pillars / ruins
        for offset in (-180, -70, 70, 180):
            px = mid_x + int(offset * (width / 1280))
            ph = int(height * rng.uniform(0.16, 0.26))
            pw = max(18, int(width * 0.025))
            draw.rectangle([px - pw // 2, horizon_y - ph, px + pw // 2, horizon_y + 20], fill=horizon_rgb)
        draw.rectangle(
            [mid_x - int(width * 0.16), horizon_y - int(height * 0.22), mid_x + int(width * 0.16), horizon_y - int(height * 0.20)],
            fill=horizon_rgb,
        )

    # Foreground dark ground strip
    draw.rectangle([0, horizon_y + 18, width, height], fill=horizon_rgb)


def _contains_non_latin(text: str) -> bool:
    return any(ord(ch) > 127 for ch in text)


def _try_openai_scene_image(
    prompt: str,
    aspect_ratio: str,
    output_path: Path,
) -> Path | None:
    if not (settings.openai_api_key and settings.enable_ai_images):
        return None

    size_map = {
        "16:9": "1792x1024",
        "9:16": "1024x1792",
        "1:1": "1024x1024",
    }
    api_size = size_map.get(aspect_ratio, "1792x1024")
    target_w, target_h = ASPECT_DIMENSIONS.get(aspect_ratio, (1280, 720))

    try:
        with httpx.Client(timeout=45.0) as client:
            resp = client.post(
                "https://api.openai.com/v1/images/generations",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json={
                    "model": "dall-e-3",
                    "prompt": prompt[:950],
                    "size": api_size,
                    "response_format": "url",
                    "n": 1,
                },
            )
            resp.raise_for_status()
            image_url = resp.json()["data"][0]["url"]
            img_resp = client.get(image_url)
            img_resp.raise_for_status()

        img = Image.open(io.BytesIO(img_resp.content)).convert("RGB")
        img = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(output_path, format="PNG", optimize=True)
        return output_path
    except Exception:
        return None


def _resize_cover(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """Resize and center-crop an image cleanly to fill target dimensions without distortion."""
    src_w, src_h = img.size
    if src_w <= 0 or src_h <= 0:
        return img.resize((target_w, target_h), Image.Resampling.LANCZOS)
    target_ratio = target_w / target_h
    src_ratio = src_w / src_h
    if src_ratio > target_ratio:
        new_w = int(src_h * target_ratio)
        left = (src_w - new_w) // 2
        img = img.crop((left, 0, left + new_w, src_h))
    elif src_ratio < target_ratio:
        new_h = int(src_w / target_ratio)
        top = (src_h - new_h) // 2
        img = img.crop((0, top, src_w, top + new_h))
    return img.resize((target_w, target_h), Image.Resampling.LANCZOS)


def _try_pollinations_scene_image(
    prompt: str,
    aspect_ratio: str,
    output_path: Path,
    seed: int = 42,
) -> Path | None:
    """Generate a realistic context-matched image via Pollinations.ai (free tier or key)."""
    if not settings.enable_pollinations:
        return None

    target_w, target_h = ASPECT_DIMENSIONS.get(aspect_ratio, (1280, 720))
    encoded = quote(prompt[:420], safe="")

    if settings.pollinations_api_key:
        url = (
            f"https://gen.pollinations.ai/image/{encoded}"
            f"?width={target_w}&height={target_h}&model=flux&nologo=true&seed={seed}"
        )
        headers = {"Authorization": f"Bearer {settings.pollinations_api_key}"}
    else:
        url = (
            f"https://image.pollinations.ai/prompt/{encoded}"
            f"?width={target_w}&height={target_h}&nologo=true&seed={seed}"
        )
        headers = {}

    for attempt in range(3):
        try:
            with httpx.Client(timeout=45.0, follow_redirects=True) as client:
                resp = client.get(url, headers=headers)
            content_type = resp.headers.get("content-type", "")
            if resp.status_code == 200 and "image" in content_type and len(resp.content) > 5000:
                img = Image.open(io.BytesIO(resp.content)).convert("RGB")
                if img.size[0] >= 200 and img.size[1] >= 200:
                    img = _resize_cover(img, target_w, target_h)
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    img.save(output_path, format="PNG", optimize=True)
                    return output_path
            if resp.status_code in (429, 500, 502, 503, 504):
                time.sleep(4.0 * (attempt + 1))
                continue
            # Non-retryable HTTP error (e.g. 401/403)
            print(f"[Pollinations] HTTP {resp.status_code} on attempt {attempt + 1}")
            return None
        except Exception as exc:
            print(f"[Pollinations] Attempt {attempt + 1} error: {type(exc).__name__}: {exc}")
            time.sleep(2.5 * (attempt + 1))
    return None


def render_scene_image(
    project_id: str,
    scene: dict[str, Any],
    style: str = "cinematic",
    aspect_ratio: str = "16:9",
    project_title: str = "",
    output_path: Path | None = None,
) -> Path:
    scene_index = int(scene.get("scene_index", 0))
    mood = str(scene.get("mood", "mystery"))
    narration = str(scene.get("narration", "")).strip()
    seed_src = f"{project_id}:{scene_index}:{mood}:{style}:{scene.get('title', '')}"
    seed = int(hashlib.sha256(seed_src.encode("utf-8")).hexdigest()[:8], 16)

    if output_path is None:
        out_dir = settings.media_dir / project_id
        out_dir.mkdir(parents=True, exist_ok=True)
        output_path = out_dir / f"scene_{scene_index:02d}.png"
    else:
        output_path.parent.mkdir(parents=True, exist_ok=True)

    # Always ensure image generators receive a clean, rich English cinematic prompt.
    raw_prompt = str(scene.get("visual_prompt") or "").strip()
    if not raw_prompt or _contains_non_latin(raw_prompt):
        ai_prompt = build_english_visual_prompt(narration, mood, style, scene_index)
    else:
        ai_prompt = raw_prompt

    # 1. OpenAI DALL-E 3 if API key is configured
    if ai_prompt:
        ai_result = _try_openai_scene_image(ai_prompt, aspect_ratio, output_path)
        if ai_result is not None:
            return ai_result

    # 2. Pollinations.ai realistic image generation (Option 1 free tier, or key if set)
    if ai_prompt:
        poll_result = _try_pollinations_scene_image(
            ai_prompt,
            aspect_ratio,
            output_path,
            seed=(seed % 999999),
        )
        if poll_result is not None:
            return poll_result

    # 3. Guaranteed offline fallback: clean atmospheric Pillow cinema frame
    width, height = ASPECT_DIMENSIONS.get(aspect_ratio, (1280, 720))
    rng = random.Random(seed)

    style_map = STYLE_PALETTES.get(style, STYLE_PALETTES["cinematic"])
    top_rgb, bottom_rgb, glow_rgb, accent_rgb, horizon_rgb = style_map.get(
        mood, style_map["mystery"]
    )

    # Vertical sky gradient
    img = Image.new("RGB", (width, height), top_rgb)
    grad_draw = ImageDraw.Draw(img)
    for y in range(height):
        t = y / max(1, height - 1)
        grad_draw.line([(0, y), (width, y)], fill=_lerp_color(top_rgb, bottom_rgb, t))

    # Atmospheric radial glow / moon
    glow_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow_layer)
    gx = int(width * rng.uniform(0.28, 0.72))
    gy = int(height * rng.uniform(0.24, 0.48))
    max_r = int(min(width, height) * 0.48)
    for step in range(18, 0, -1):
        radius = int(max_r * (step / 18))
        alpha = int(16 * (1 - step / 20))
        glow_draw.ellipse(
            [gx - radius, gy - radius, gx + radius, gy + radius],
            fill=(*glow_rgb, max(2, alpha)),
        )
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=28))
    img = Image.alpha_composite(img.convert("RGBA"), glow_layer)

    # Moon / celestial orb & stars
    sky_draw = ImageDraw.Draw(img)
    star_count = 48 if style in ("dark", "cinematic", "animated") else 22
    for _ in range(star_count):
        sx = rng.randint(24, width - 24)
        sy = rng.randint(20, int(height * 0.56))
        sr = rng.choice([1, 1, 2])
        alpha = rng.randint(80, 210)
        sky_draw.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(255, 250, 240, alpha))

    moon_r = max(24, int(min(width, height) * rng.uniform(0.055, 0.085)))
    sky_draw.ellipse(
        [gx - moon_r, gy - moon_r, gx + moon_r, gy + moon_r],
        fill=(*glow_rgb, 165),
    )

    # Architectural silhouette foreground
    sil_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sil_draw = ImageDraw.Draw(sil_layer)
    _draw_silhouette_scene(sil_draw, width, height, (*horizon_rgb, 245), (*accent_rgb, 180), rng, scene_index)

    # Mist band near horizon
    mist_y = int(height * 0.60)
    for offset in range(-36, 56, 8):
        alpha = max(0, 28 - abs(offset) // 2)
        sil_draw.rectangle([0, mist_y + offset, width, mist_y + offset + 12], fill=(*glow_rgb, alpha))

    img = Image.alpha_composite(img, sil_layer)

    # Bottom atmospheric shadow fade (clean full-bleed cinema frame — no baked text/watermarks)
    scrim = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    scrim_draw = ImageDraw.Draw(scrim)
    scrim_start = int(height * 0.70)
    for y in range(scrim_start, height):
        t = (y - scrim_start) / max(1, height - scrim_start)
        alpha = int(130 * (t ** 1.4))
        scrim_draw.line([(0, y), (width, y)], fill=(6, 7, 12, alpha))
    img = Image.alpha_composite(img, scrim)

    img.convert("RGB").save(output_path, format="PNG", optimize=True)
    return output_path


_ELEVENLABS_VOICE_MAP: dict[str, str] = {
    "rahasya-deep": "JBFqnCBsd6RMkjVDRZzb",      # George - Warm, Captivating Storyteller
    "narrator-warm": "EXAVITQu4vr4xnSDxMaL",     # Sarah - Mature, Reassuring, Confident
    "mystery-whisper": "CwhRBWXzGAHq8TQ4Fs17",   # Roger - Laid-Back, Casual, Resonant
    "documentary-crisp": "Xb7hH8MSUJpSbSDYk0k2", # Alice - Clear, Engaging Educator
}

_MPEG_BITRATES_V1_L3 = [
    0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0
]
_MPEG_BITRATES_V2_L3 = [
    0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0
]
_MPEG_SAMPLERATES = {
    3: [44100, 48000, 32000],  # MPEG1
    2: [22050, 24000, 16000],  # MPEG2
    0: [11025, 12000, 8000],   # MPEG2.5
}


def measure_mp3_duration(path: Path) -> float | None:
    """Estimate duration in seconds for an MP3 file by scanning MPEG Layer III headers."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if not data:
        return None

    pos = 0
    length = len(data)
    # Skip optional ID3v2 header
    if length >= 10 and data[:3] == b"ID3":
        tag_size = (
            ((data[6] & 0x7F) << 21)
            | ((data[7] & 0x7F) << 14)
            | ((data[8] & 0x7F) << 7)
            | (data[9] & 0x7F)
        )
        pos = 10 + tag_size

    total_seconds = 0.0
    frames = 0
    while pos + 4 <= length:
        if data[pos] != 0xFF or (data[pos + 1] & 0xE0) != 0xE0:
            pos += 1
            continue
        b1, b2 = data[pos + 1], data[pos + 2]
        version_id = (b1 >> 3) & 0x03
        layer = (b1 >> 1) & 0x03
        bitrate_idx = (b2 >> 4) & 0x0F
        sr_idx = (b2 >> 2) & 0x03
        padding = (b2 >> 1) & 0x01

        if version_id == 1 or layer != 1 or bitrate_idx in (0, 15) or sr_idx == 3:
            pos += 1
            continue

        sample_rate = _MPEG_SAMPLERATES[version_id][sr_idx]
        if version_id == 3:
            bitrate = _MPEG_BITRATES_V1_L3[bitrate_idx] * 1000
            samples_per_frame = 1152
            frame_len = (144 * bitrate) // sample_rate + padding
        else:
            bitrate = _MPEG_BITRATES_V2_L3[bitrate_idx] * 1000
            samples_per_frame = 576
            frame_len = (72 * bitrate) // sample_rate + padding

        if frame_len <= 0:
            pos += 1
            continue

        total_seconds += samples_per_frame / sample_rate
        frames += 1
        pos += frame_len

    if frames > 0 and total_seconds > 0:
        return round(total_seconds, 2)
    # Fallback assuming 128 kbps CBR
    return round(length / 16000.0, 2)


def _parse_elevenlabs_error(resp: httpx.Response) -> dict[str, str]:
    code = f"http_{resp.status_code}"
    detail_msg = ""
    try:
        body = resp.json()
        detail = body.get("detail", body) if isinstance(body, dict) else {}
        if isinstance(detail, dict):
            code = str(detail.get("status") or detail.get("code") or code)
            detail_msg = str(detail.get("message") or "")
        elif isinstance(detail, str):
            detail_msg = detail
    except Exception:
        detail_msg = resp.text[:220].strip()

    lowered = f"{code} {detail_msg}".lower()
    if (
        resp.status_code == 402
        or "quota_exceeded" in lowered
        or "insufficient_credit" in lowered
        or "character_limit" in lowered
        or "exceeds your quota" in lowered
    ):
        return {
            "code": "quota_exceeded",
            "message": (
                "ElevenLabs voiceover credit limit reached — generated ambient soundtrack only. "
                "Top up credits or update ELEVENLABS_API_KEY in backend/.env."
            ),
            "detail": detail_msg,
        }
    if resp.status_code == 429:
        return {
            "code": "rate_limited",
            "message": "ElevenLabs rate limit hit while generating voiceover. Retry in a moment.",
            "detail": detail_msg,
        }
    if "missing_permissions" in lowered:
        return {
            "code": "missing_permissions",
            "message": f"ElevenLabs API key is missing required permissions ({detail_msg or code}).",
            "detail": detail_msg,
        }
    if resp.status_code == 401:
        return {
            "code": "unauthorized",
            "message": "ElevenLabs API key was rejected (401 Unauthorized). Check ELEVENLABS_API_KEY in backend/.env.",
            "detail": detail_msg,
        }
    return {
        "code": code,
        "message": f"ElevenLabs TTS failed ({resp.status_code}): {detail_msg or code}",
        "detail": detail_msg,
    }


def synthesize_scene_voiceover_result(
    project_id: str,
    scene: dict[str, Any],
    voice: str = "rahasya-deep",
    language: str = "te",
) -> tuple[Path | None, dict[str, str] | None]:
    """Generate spoken narration MP3 via ElevenLabs, returning (path, structured_error)."""
    if not settings.elevenlabs_api_key:
        return None, None

    narration = str(scene.get("narration", "")).strip()
    if not narration:
        return None, None

    scene_index = int(scene.get("scene_index", 0))
    out_dir = settings.media_dir / project_id
    out_dir.mkdir(parents=True, exist_ok=True)
    output_path = out_dir / f"voice_{scene_index:02d}.mp3"

    voice_id = _ELEVENLABS_VOICE_MAP.get(voice, settings.elevenlabs_voice_id)
    model_id = settings.elevenlabs_model_id or "eleven_v3"
    # eleven_v3 supports Telugu (te) and uses natural prosody by default.
    payload: dict[str, Any] = {
        "text": narration,
        "model_id": model_id,
    }
    if language in ("te", "en") and model_id.startswith("eleven_v"):
        payload["language_code"] = language

    if model_id != "eleven_v3":
        stability_map = {
            "rahasya-deep": 0.48,
            "narrator-warm": 0.62,
            "mystery-whisper": 0.38,
            "documentary-crisp": 0.72,
        }
        payload["voice_settings"] = {
            "stability": stability_map.get(voice, 0.55),
            "similarity_boost": 0.75,
        }

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128"
    try:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(
                url,
                headers={
                    "xi-api-key": settings.elevenlabs_api_key,
                    "Content-Type": "application/json",
                    "Accept": "audio/mpeg",
                },
                json=payload,
            )
        if resp.status_code != 200:
            err = _parse_elevenlabs_error(resp)
            print(f"[ElevenLabs TTS] Scene {scene_index} failed: {err['code']}: {err['message']}")
            return None, err
        if resp.content:
            output_path.write_bytes(resp.content)
            return output_path, None
        return None, {"code": "empty_audio", "message": "ElevenLabs returned empty audio."}
    except Exception as exc:
        err_msg = f"{type(exc).__name__}: {exc}"
        print(f"[ElevenLabs TTS] Scene {scene_index} failed: {err_msg}")
        return None, {
            "code": "network_error",
            "message": f"Could not reach ElevenLabs TTS ({type(exc).__name__}).",
            "detail": err_msg,
        }


def synthesize_scene_voiceover(
    project_id: str,
    scene: dict[str, Any],
    voice: str = "rahasya-deep",
    language: str = "te",
) -> Path | None:
    """Backward-compatible wrapper returning only the generated MP3 path or None."""
    path, _err = synthesize_scene_voiceover_result(
        project_id, scene, voice=voice, language=language
    )
    return path


_credits_cache: dict[str, Any] = {"ts": 0.0, "key": "", "data": None}


def get_elevenlabs_credits(force_refresh: bool = False) -> dict[str, Any]:
    """Query ElevenLabs subscription quota, caching briefly to avoid unnecessary API calls."""
    if not settings.elevenlabs_api_key:
        return {
            "provider": "elevenlabs",
            "configured": False,
            "status": "not_configured",
            "tier": None,
            "character_count": None,
            "character_limit": None,
            "remaining_characters": None,
            "percent_remaining": None,
            "reset_unix": None,
            "message": "No ElevenLabs API key configured (using ambient soundtrack fallback).",
        }

    now = time.time()
    if (
        not force_refresh
        and _credits_cache["data"] is not None
        and _credits_cache["key"] == settings.elevenlabs_api_key
        and (now - _credits_cache["ts"]) < 60.0
    ):
        return _credits_cache["data"]

    result: dict[str, Any]
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(
                "https://api.elevenlabs.io/v1/user/subscription",
                headers={"xi-api-key": settings.elevenlabs_api_key},
            )
        if resp.status_code == 200:
            sub = resp.json()
            used = int(sub.get("character_count") or 0)
            limit = int(sub.get("character_limit") or 0)
            remaining = max(0, limit - used)
            pct = round((remaining / limit) * 100, 1) if limit > 0 else 0.0
            if limit > 0 and remaining <= 0:
                status = "exhausted"
                msg = "ElevenLabs voiceover credits are exhausted. Top up or update your API key."
            elif limit > 0 and pct < 20.0:
                status = "low"
                msg = f"Low ElevenLabs credits: {remaining:,} of {limit:,} characters left."
            else:
                status = "ok"
                msg = f"{remaining:,} of {limit:,} characters remaining."
            result = {
                "provider": "elevenlabs",
                "configured": True,
                "status": status,
                "tier": sub.get("tier"),
                "character_count": used,
                "character_limit": limit,
                "remaining_characters": remaining,
                "percent_remaining": pct,
                "reset_unix": sub.get("next_character_count_reset_unix"),
                "message": msg,
            }
        else:
            err = _parse_elevenlabs_error(resp)
            if err["code"] == "missing_permissions":
                result = {
                    "provider": "elevenlabs",
                    "configured": True,
                    "status": "missing_permissions",
                    "tier": None,
                    "character_count": None,
                    "character_limit": None,
                    "remaining_characters": None,
                    "percent_remaining": None,
                    "reset_unix": None,
                    "message": "ElevenLabs TTS is active. Enable the user_read permission on your key to view live credit balance.",
                }
            else:
                result = {
                    "provider": "elevenlabs",
                    "configured": True,
                    "status": err["code"],
                    "tier": None,
                    "character_count": None,
                    "character_limit": None,
                    "remaining_characters": None,
                    "percent_remaining": None,
                    "reset_unix": None,
                    "message": err["message"],
                }
    except Exception as exc:
        result = {
            "provider": "elevenlabs",
            "configured": True,
            "status": "error",
            "tier": None,
            "character_count": None,
            "character_limit": None,
            "remaining_characters": None,
            "percent_remaining": None,
            "reset_unix": None,
            "message": f"Could not check ElevenLabs balance ({type(exc).__name__}).",
        }

    _credits_cache["ts"] = now
    _credits_cache["key"] = settings.elevenlabs_api_key
    _credits_cache["data"] = result
    return result


def synthesize_ambient_audio(
    project_id: str,
    scenes: list[dict[str, Any]],
    voice: str = "rahasya-deep",
    sample_rate: int = 22050,
) -> Path:
    out_dir = settings.media_dir / project_id
    out_dir.mkdir(parents=True, exist_ok=True)
    output_path = out_dir / "soundtrack.wav"

    # Subtle voice-profile warmth tuning
    pitch_mult = {
        "rahasya-deep": 0.92,
        "narrator-warm": 1.0,
        "mystery-whisper": 1.08,
        "documentary-crisp": 1.04,
    }.get(voice, 1.0)

    total_frames = bytearray()
    global_t = 0.0
    dt = 1.0 / sample_rate

    for scene in scenes:
        duration = max(1.0, float(scene.get("duration", 6.0)))
        mood = str(scene.get("mood", "mystery"))
        f1, f2, f3 = _MOOD_AUDIO_FREQ.get(mood, _MOOD_AUDIO_FREQ["mystery"])
        f1 *= pitch_mult
        f2 *= pitch_mult
        f3 *= pitch_mult

        num_samples = int(duration * sample_rate)
        fade_len = min(int(sample_rate * 0.65), num_samples // 4)

        for i in range(num_samples):
            t = global_t + i * dt
            # Smooth fade in/out per scene segment
            env = 1.0
            if i < fade_len:
                env = i / max(1, fade_len)
            elif i > num_samples - fade_len:
                env = (num_samples - i) / max(1, fade_len)

            # Gentle slow breathing LFO + subtle rhythmic suspense pulse
            lfo = 0.72 + 0.28 * math.sin(2.0 * math.pi * 0.16 * t)
            pulse = 0.84 + 0.16 * math.sin(2.0 * math.pi * 0.55 * t)

            # Subtle mystery bell chime every 4 seconds for clear melodic presence
            chime_phase = (i * dt) % 4.0
            chime_env = math.exp(-chime_phase * 2.2) if chime_phase < 2.4 else 0.0
            chime = 0.20 * math.sin(2.0 * math.pi * (f3 * 2.0) * t) * chime_env

            val = (
                0.34 * math.sin(2.0 * math.pi * f1 * t)
                + 0.26 * math.sin(2.0 * math.pi * f2 * t)
                + 0.20 * math.sin(2.0 * math.pi * f3 * t) * lfo
                + 0.10 * math.sin(2.0 * math.pi * (f2 * 2.0) * t)
                + chime
            ) * env * pulse * 0.68

            sample = max(-32767, min(32767, int(val * 32767)))
            total_frames.extend(struct.pack("<h", sample))

        global_t += duration

    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(total_frames))

    return output_path


def try_compile_mp4(
    project_id: str,
    scenes: list[dict[str, Any]],
    audio_path: Path,
    aspect_ratio: str = "16:9",
) -> Path | None:
    if not settings.ffmpeg_path:
        return None

    out_dir = settings.media_dir / project_id
    output_mp4 = out_dir / "video.mp4"
    width, height = ASPECT_DIMENSIONS.get(aspect_ratio, (1280, 720))

    # First attempt: per-scene Ken Burns zoompan segments joined together
    segment_paths: list[Path] = []
    fps = 24
    try:
        for scene in scenes:
            scene_index = int(scene.get("scene_index", 0))
            img_path = out_dir / f"scene_{scene_index:02d}.png"
            if not img_path.is_file():
                continue
            dur = max(1.0, float(scene.get("duration", 6.0)))
            frames = max(fps, int(round(dur * fps)))
            seg_path = out_dir / f"seg_{scene_index:02d}.mp4"
            motion = str(scene.get("camera_motion", "slow-zoom-in"))
            if motion == "slow-zoom-out":
                zoom_expr = f"if(eq(on,1),1.12,max(1.0,zoom-0.12/{frames}))"
            else:
                zoom_expr = f"min(zoom+0.10/{frames},1.10)"

            seg_cmd = [
                settings.ffmpeg_path,
                "-y",
                "-loop", "1",
                "-i", str(img_path),
                "-vf",
                f"zoompan=z='{zoom_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={width}x{height}:fps={fps}",
                "-t", f"{dur:.2f}",
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-an",
                str(seg_path),
            ]
            subprocess.run(seg_cmd, check=True, capture_output=True, timeout=120)
            if seg_path.is_file():
                segment_paths.append(seg_path)

        if segment_paths:
            seg_list = out_dir / "segments.txt"
            seg_lines = [
                f"file '{str(p).replace(chr(92), '/')}'"
                for p in segment_paths
            ]
            seg_list.write_text("\n".join(seg_lines) + "\n", encoding="utf-8")
            join_cmd = [
                settings.ffmpeg_path,
                "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(seg_list),
                "-i", str(audio_path),
                "-c:v", "copy",
                "-c:a", "aac",
                "-shortest",
                "-movflags", "+faststart",
                str(output_mp4),
            ]
            subprocess.run(join_cmd, check=True, capture_output=True, timeout=180)
            for seg in segment_paths:
                seg.unlink(missing_ok=True)
            seg_list.unlink(missing_ok=True)
            if output_mp4.is_file():
                return output_mp4
    except Exception:
        for seg in segment_paths:
            seg.unlink(missing_ok=True)

    # Fallback: simple concat demuxer
    concat_file = out_dir / "concat.txt"
    lines: list[str] = []
    last_img: Path | None = None
    for scene in scenes:
        scene_index = int(scene.get("scene_index", 0))
        img_path = out_dir / f"scene_{scene_index:02d}.png"
        if not img_path.is_file():
            continue
        dur = max(1.0, float(scene.get("duration", 6.0)))
        escaped = str(img_path).replace("\\", "/").replace("'", "'\\''")
        lines.append(f"file '{escaped}'")
        lines.append(f"duration {dur:.2f}")
        last_img = img_path

    if not lines or last_img is None:
        return None

    escaped_last = str(last_img).replace("\\", "/").replace("'", "'\\''")
    lines.append(f"file '{escaped_last}'")
    concat_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    cmd = [
        settings.ffmpeg_path,
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_file),
        "-i", str(audio_path),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-shortest",
        "-movflags", "+faststart",
        str(output_mp4),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=180)
        return output_mp4 if output_mp4.is_file() else None
    except Exception:
        return None


def delete_project_media(project_id: str) -> None:
    media_path = settings.media_dir / project_id
    if media_path.exists():
        shutil.rmtree(media_path, ignore_errors=True)
