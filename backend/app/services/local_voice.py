"""Isolate eSpeak's native, process-global callback in a short-lived worker."""
import ctypes as ct
import os
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path
from uuid import uuid4


def voice_python():
    if find_spec("espeakng_loader"):
        return sys.executable
    venv = Path(__file__).resolve().parents[2] / "venv"
    exe = venv / "Scripts/python.exe"
    if exe.is_file() and (venv / "Lib/site-packages/espeakng_loader/espeak-ng.dll").is_file():
        return str(exe)
    return None


def synthesize(language, text):
    import espeakng_loader

    library = ct.CDLL(str(espeakng_loader.get_library_path()))
    data = Path(espeakng_loader.get_data_path())
    if data.name == "espeak-ng-data":
        data = data.parent
    rate = library.espeak_Initialize(2, 0, os.fsencode(data), 0x8000)
    if rate != 22050 or library.espeak_SetVoiceByName(language.encode()) != 0:
        raise RuntimeError("Offline voice unavailable")
    library.espeak_SetParameter(1, 152, 0)
    library.espeak_SetParameter(3, 40, 0)
    samples = bytearray()

    @ct.CFUNCTYPE(ct.c_int, ct.c_void_p, ct.c_int, ct.c_void_p)
    def collect(buffer, count, events):
        if buffer and count:
            samples.extend(ct.string_at(buffer, count * 2))
        return 0

    library.espeak_SetSynthCallback(collect)
    if library.espeak_Synth(text, ct.c_size_t(len(text)+1), 0, 1, 0, 1, None, None):
        raise RuntimeError("Offline speech failed")
    library.espeak_Terminate()
    if not any(samples):
        raise RuntimeError("Empty speech")
    return samples


def offline_voice(folder, scene, language, ffmpeg):
    python = voice_python()
    if not python or not ffmpeg or not scene["narration"].strip():
        return None
    folder.mkdir(parents=True, exist_ok=True)
    output = folder / f"voice_{scene['scene_index']:02d}_{uuid4().hex}.mp3"
    try:
        pcm = subprocess.run(
            [python, "-B", str(Path(__file__).resolve()), "te" if language == "te" else "en-us"],
            input=scene["narration"].encode("utf8"), capture_output=True, check=True, timeout=25,
        ).stdout
        subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-f", "s16le", "-ar", "22050",
                        "-ac", "1", "-i", "-", "-c:a", "libmp3lame", "-b:a", "96k", output],
                       input=pcm, capture_output=True, check=True, timeout=30)
        return output
    except (OSError, subprocess.SubprocessError):
        output.unlink(missing_ok=True)
        return None


if __name__ == "__main__":
    sys.stdout.buffer.write(synthesize(sys.argv[1], sys.stdin.buffer.read()))
