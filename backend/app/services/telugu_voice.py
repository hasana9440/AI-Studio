"""Offline Telugu Tiny-Voca worker. No runtime downloads or remote synthesis."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
from uuid import uuid4

MODEL = Path(__file__).resolve().parents[2] / "data/tiny_voca"
# Jaya325/telugu-tiny-voca revision d4585afd2c2accecc4e2ef0de110b36854a204f3.
FILES = {
    "model.py": "6c556d86f0114a1a62d9b1f2f94854a191a449ccfd2c9bc32a4ea568b2949b8d",
    "synthesizer.py": "d5892259cdf2d38f835052a47cb230f029927f22e8dcc3689d8e6db2b1d83ac8",
    "phonemizer.py": "83d059b5ff6035bbb29399c7682bcbaf6a27ba1894294d23eb034f07eb0efe6a",
    "best.pt": "1af492e37856df6e8c7a8a2e9f9d1a69bd516843482b844fd8731f28f44ad539",
}
_lock = threading.Lock()


def available():
    return all((MODEL / f).is_file() for f in FILES) and (
        Path(sys.base_prefix) / "Lib/site-packages/torch").is_dir()


def generate(folder, scenes, ffmpeg):
    if not scenes or not ffmpeg or not available():
        return {}
    python = Path(sys.base_prefix) / "python.exe"
    folder.mkdir(parents=True, exist_ok=True)
    outputs = {}
    with _lock, tempfile.TemporaryDirectory() as work:
        try:
            subprocess.run([python, "-I", "-B", Path(__file__).resolve()], cwd=work,
                           input=json.dumps([s["narration"] for s in scenes]).encode(),
                           capture_output=True, check=True, timeout=90 + 45*len(scenes))
            for i, scene in enumerate(scenes):
                raw = Path(work) / f"{i}.pcm"
                if not raw.exists():
                    continue
                path = folder / f"voice_{scene['scene_index']:02d}_{uuid4().hex}.mp3"
                subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-f", "s16le", "-ar", "24000",
                                "-ac", "1", "-i", raw, "-c:a", "libmp3lame", "-b:a", "112k", path],
                               capture_output=True, check=True, timeout=30)
                outputs[scene["id"]] = path
        except (OSError, subprocess.SubprocessError):
            return {}
    return outputs


def worker():
    # Only load verified source files from an isolated working directory.
    for name, digest in FILES.items():
        data = (MODEL / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Unexpected model file")
        Path(name).write_bytes(data)
    import torch
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    sys.path.append(os.getcwd())
    from model import TeluguTinyVoca
    from phonemizer import TeluguPhonemizer
    g2p = TeluguPhonemizer()
    ck = torch.load("best.pt", map_location="cpu", weights_only=True)
    net = TeluguTinyVoca(vocab_size=g2p.vocab_size, num_speakers=len(ck["speaker_map"]),
                         num_styles=len(ck["style_map"]), cfg_model=ck["cfg"]["model"],
                         cfg_audio=ck["cfg"]["audio"])
    net.load_state_dict(ck["gen"])
    net.eval()
    with torch.inference_mode():
        for i, text in enumerate(json.load(sys.stdin)):
            if not re.search(r"[\u0c00-\u0c7f]", text) or re.search("[a-zA-Z]", text):
                continue
            chunks = []
            for phrase in re.split(r"(?<=[.!?।])\s+|\s+[—–]\s+", text.strip()):
                phrase = re.sub('[“”"‌‍]', '', phrase).strip()
                if not phrase:
                    continue
                tokens, stress, _ = g2p.encode(phrase)
                if not tokens or len(tokens) > 300:
                    chunks = []
                    break
                wave = net.synthesize(torch.tensor(tokens), torch.tensor(stress), speaker_id=0,
                                      style_id=0, duration_scale=1.08).flatten()
                if wave.numel() < 2400 or not wave.isfinite().all() or wave.abs().max() < .001:
                    chunks = []
                    break
                wave = wave - wave.mean()
                wave[:120] *= torch.linspace(0, 1, 120)
                wave[-120:] *= torch.linspace(1, 0, 120)
                if chunks:
                    chunks.append(torch.zeros(7200))
                chunks.append(wave)
            if chunks:
                audio = torch.cat(chunks)
                pcm = (audio * (26500 / audio.abs().max())).short()
                Path(f"{i}.pcm").write_bytes(pcm.numpy().tobytes())


if __name__ == "__main__":
    worker()
