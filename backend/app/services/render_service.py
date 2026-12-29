"""Local export from a saved storyboard. No provider clients are used here."""
import os
import re
import subprocess
from array import array
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from app.core.config import settings
from app.models.schemas import RenderRequest
from app.services.script_service import build_srt_captions

FPS = 24
RATE = 48000


class RenderError(Exception):
    pass


def asset(pid, url, extension):
    prefix = f"/media/{pid}/"
    if not url or not url.startswith(prefix):
        return None
    name = url[len(prefix):].split("?")[0]
    if not re.fullmatch(r"[\w-]+\." + extension, name, re.ASCII):
        return None
    root = settings.media_dir.resolve()
    path = root / pid / name
    if path.resolve() != path or path.parent.parent != root or not path.is_file():
        return None
    return path


def run(directory, step, *args):
    if not settings.ffmpeg_path:
        raise RenderError("FFmpeg unavailable. Install backend requirements or set FFMPEG_PATH and restart.")
    try:
        result = subprocess.run(
            [settings.ffmpeg_path, "-nostdin", "-hide_banner", "-loglevel", "warning",
             "-xerror", "-filter_threads", "1", "-filter_complex_threads", "1", *args],
            cwd=directory, capture_output=True, timeout=600,
        )
    except subprocess.TimeoutExpired:
        raise RenderError(f"{step} timed out. Try 360p preview.") from None
    except OSError:
        raise RenderError("Cannot start FFmpeg. Check FFMPEG_PATH and restart.") from None
    log = result.stderr.decode(errors="replace")
    if "Glyph 0x" in log or "failed to find any fallback" in log:
        raise RenderError("Missing subtitle glyphs. Install Nirmala UI or disable subtitles.")
    if result.returncode:
        if "subtitles" in log or "ass_read" in log:
            raise RenderError("Subtitle rendering failed. Use FFmpeg with libass or disable subtitles.")
        raise RenderError(f"{step} failed. Check media and disk space. {log.strip()[-300:]}")
    return result.stdout


def camera(motion, frames, w, h):
    t = f"(on/{max(1, frames-1)})"
    z, x, y = f"1+0.12*{t}", "0.5", "0.5"
    if motion == "slow-zoom-out":
        z = f"1.12-0.12*{t}"
    elif motion.startswith("pan-"):
        z, x = "1.15", t if motion == "pan-right" else f"(1-{t})"
    elif motion == "tilt-up":
        z, y = "1.15", f"(1-{t})"
    elif motion == "static-pulse":
        z = f"1+0.02*sin(PI*{t})"
    elif motion == "ken-burns":
        x = t
    return (f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,"
            f"format=yuv444p,zoompan=z='{z}':x='(iw-iw/zoom)*{x}':y='(ih-ih/zoom)*{y}'"
            f":d={frames}:s={w}x{h}:fps={FPS},format=yuv420p")


def subtitle_filter(tmp, scene, options, width, height):
    if not options.subtitles:
        return ""
    if os.name == "nt" and not (Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/Nirmala.ttf").exists():
        raise RenderError("Install Nirmala UI for Telugu captions or disable subtitles.")
    font = "Nirmala UI" if os.name == "nt" else "Noto Sans Telugu"
    (tmp / "cue.srt").write_text(build_srt_captions([scene]), encoding="utf8")
    size = round(options.font_size * 288 * min(width, height) / (720 * height), 2)
    align = 2 if options.position == "bottom" else 8
    return (f",subtitles=cue.srt:force_style='FontName={font},FontSize={size},"
            f"Alignment={align},MarginV=22,Outline=1,Shadow=1'")


def voice_pcm(tmp, path, samples, label):
    if not path:
        return bytes(samples * 2)
    pcm = run(tmp, label + " narration", "-i", path, "-t", str(samples/RATE + 1),
              "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-")
    data = array("h", pcm)
    if len(data) > samples + RATE // 20:
        raise RenderError(f"{label} narration is longer than the scene. Increase its duration.")
    peak = max(abs(min(data, default=0)), max(data, default=0))
    if peak < 16:
        raise RenderError(f"{label} narration is silent.")
    gain = min(4, 26000 / peak)
    return array("h", (int(v * gain) for v in data[:samples])).tobytes().ljust(samples*2, b"\0")


def render(project, options: RenderRequest, progress):
    pid, scenes = project["id"], project["scenes"]
    if not scenes:
        raise RenderError("No saved scenes to export.")
    short = options.resolution
    long = short * 16 // 9
    w, h = {"9:16": (short, long), "16:9": (long, short), "1:1": (short, short)}[project["aspect_ratio"]]
    music = asset(pid, project.get("audio_url"), "wav") if options.music_percent else None
    if options.music_percent and not music:
        raise RenderError("Missing soundtrack. Set background volume to 0% to export without it.")
    inputs = []
    missing = []
    for i, scene in enumerate(scenes, 1):
        image = asset(pid, scene.get("image_url"), "png")
        voice = asset(pid, scene.get("audio_url"), "mp3")
        if not image:
            raise RenderError(f"Scene {i} is missing its PNG image.")
        if not voice:
            missing.append(str(i))
        inputs.append((scene, image, voice))
    if missing and not options.allow_silence:
        raise RenderError("Missing narration in scenes " + ", ".join(missing) + ". Allow silent scenes to continue.")

    total = sum(s["duration"] for s in scenes)
    elapsed = frames_done = 0
    output = settings.media_dir / pid / f"video_{uuid4().hex}.mp4"
    with TemporaryDirectory(dir=output.parent) as folder:
        tmp = Path(folder)
        with (tmp / "voice.raw").open("wb") as track, (tmp / "list.txt").open("w") as playlist:
            for i, (scene, image, voice) in enumerate(inputs, 1):
                progress(5 + int(85 * elapsed / total), f"render_scene_{i}_of_{len(inputs)}")
                elapsed += scene["duration"]
                frames = round(elapsed * FPS) - frames_done
                frames_done += frames
                track.write(voice_pcm(tmp, voice, frames * RATE // FPS, f"Scene {i}"))
                filters = camera(scene["camera_motion"], frames, w, h)
                filters += subtitle_filter(tmp, scene, options, w, h)
                run(tmp, f"Scene {i} video", "-i", image, "-vf", filters, "-frames:v", str(frames),
                    "-c:v", "libx264", "-threads", "2", "-preset", "veryfast",
                    "-crf", "19" if options.quality == "high" else "23", f"{i}.mp4")
                playlist.write(f"file '{i}.mp4'\n")

        progress(92, "render_mixing_audio")
        extra = []
        mix = "[1:a]anull"
        if music:
            extra = ["-stream_loop", "-1", "-i", music]
            mix = (f"[2:a]aresample={RATE},volume={options.music_percent/100}[bg];"
                   "[1:a][bg]amix=inputs=2:duration=first:normalize=0")
        run(tmp, "Final audio mix", "-f", "concat", "-i", "list.txt",
            "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "voice.raw", *extra,
            "-filter_complex", mix + ",alimiter=limit=0.9:level=false:latency=true[out]",
            "-map", "0:v", "-map", "[out]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
            "-t", str(frames_done/FPS), "-movflags", "+faststart", "final.mp4")
        (tmp / "final.mp4").replace(output)
    return f"/media/{pid}/{output.name}", missing
