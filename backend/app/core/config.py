from __future__ import annotations

import os
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]


def _load_dotenv_if_present(env_path: Path) -> None:
    if not env_path.is_file():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
    except OSError:
        pass


_load_dotenv_if_present(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    app_name: str = "Rahasya AI Studio"
    app_description: str = "AI-powered Telugu video creation platform"
    app_version: str = "1.0.0"
    debug: bool = field(default_factory=lambda: os.getenv("DEBUG", "false").lower() == "true")

    data_dir: Path = field(default_factory=lambda: Path(os.getenv("DATA_DIR", str(BASE_DIR / "data"))))
    media_dir: Path = field(
        default_factory=lambda: Path(os.getenv("MEDIA_DIR", str(BASE_DIR / "data" / "media")))
    )
    db_path: Path = field(
        default_factory=lambda: Path(os.getenv("DB_PATH", str(BASE_DIR / "data" / "rahasya.db")))
    )

    cors_origins: list[str] = field(
        default_factory=lambda: [
            origin.strip()
            for origin in os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
            ).split(",")
            if origin.strip()
        ]
    )

    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", "").strip())
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip())
    elevenlabs_api_key: str = field(default_factory=lambda: os.getenv("ELEVENLABS_API_KEY", "").strip())
    elevenlabs_voice_id: str = field(
        default_factory=lambda: os.getenv("ELEVENLABS_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb").strip()
    )
    elevenlabs_model_id: str = field(
        default_factory=lambda: os.getenv("ELEVENLABS_MODEL_ID", "eleven_v3").strip()
    )
    enable_ai_images: bool = field(
        default_factory=lambda: os.getenv("ENABLE_AI_IMAGES", "true").lower() == "true"
    )
    pollinations_api_key: str = field(
        default_factory=lambda: os.getenv("POLLINATIONS_API_KEY", "").strip()
    )
    enable_pollinations: bool = field(
        default_factory=lambda: os.getenv("ENABLE_POLLINATIONS", "true").lower() == "true"
    )

    ffmpeg_path: str | None = field(
        default_factory=lambda: os.getenv("FFMPEG_PATH") or shutil.which("ffmpeg")
    )

    started_at: float = field(default_factory=time.time)

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.media_dir.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    @property
    def capabilities(self) -> dict[str, object]:
        if self.openai_api_key and self.enable_ai_images:
            visual_engine = "openai-dalle3"
        elif self.enable_pollinations:
            visual_engine = (
                "pollinations-flux" if self.pollinations_api_key else "pollinations-free"
            )
        else:
            visual_engine = "pillow-cinema-renderer"
        return {
            "llm_provider": (
                "openai"
                if self.openai_api_key
                else "gemini"
                if self.gemini_api_key
                else "local-telugu-engine"
            ),
            "tts_provider": "elevenlabs" if self.elevenlabs_api_key else "ambient-synth",
            "visual_engine": visual_engine,
            "video_encoder": "ffmpeg-mp4" if self.ffmpeg_path else "interactive-storyboard-player",
            "ffmpeg_available": bool(self.ffmpeg_path),
            "languages": ["te", "en"],
        }


settings = Settings()
