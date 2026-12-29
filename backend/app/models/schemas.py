from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

StyleType = Literal["cinematic", "documentary", "dark", "animated"]
AspectRatioType = Literal["16:9", "9:16", "1:1"]
LanguageType = Literal["te", "en"]
ProjectStatusType = Literal["draft", "generating", "ready", "failed"]
MoodType = Literal["mystery", "tension", "reveal", "calm", "dramatic", "eerie"]
CameraMotionType = Literal[
    "slow-zoom-in",
    "slow-zoom-out",
    "pan-left",
    "pan-right",
    "tilt-up",
    "ken-burns",
    "static-pulse",
]
VoiceType = Literal[
    "rahasya-deep",
    "narrator-warm",
    "mystery-whisper",
    "documentary-crisp",
]


class ProjectCreate(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    script: str = Field(min_length=10, max_length=5000)
    duration: int = Field(default=60, ge=15, le=180)
    style: StyleType = Field(default="cinematic")
    voice: VoiceType = Field(default="rahasya-deep")
    aspect_ratio: AspectRatioType = Field(default="16:9")
    language: LanguageType = Field(default="te")
    auto_generate: bool = Field(default=True)


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=120)
    script: str | None = Field(default=None, min_length=10, max_length=5000)
    duration: int | None = Field(default=None, ge=15, le=180)
    style: StyleType | None = None
    voice: VoiceType | None = None
    aspect_ratio: AspectRatioType | None = None
    language: LanguageType | None = None


class SceneCreate(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    narration: str = Field(min_length=4, max_length=2000)
    visual_prompt: str = Field(default="", max_length=1000)
    camera_motion: CameraMotionType = Field(default="slow-zoom-in")
    mood: MoodType = Field(default="mystery")
    duration: float = Field(default=8.0, ge=2.0, le=60.0)


class SceneUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=120)
    narration: str | None = Field(default=None, min_length=4, max_length=2000)
    visual_prompt: str | None = Field(default=None, max_length=1000)
    camera_motion: CameraMotionType | None = None
    mood: MoodType | None = None
    duration: float | None = Field(default=None, ge=2.0, le=60.0)
    regenerate_visual: bool = Field(default=False)


class SceneReorderRequest(BaseModel):
    scene_ids: list[str] = Field(min_length=1)


class RenderRequest(BaseModel):
    motion: Literal["storyboard", "still", "gentle", "dramatic"] = "storyboard"
    transition: Literal["cut", "dissolve", "black"] = "cut"
    transition_seconds: float = Field(default=0.6, ge=0.2, le=1.5)
    grade: Literal["original", "moonlight", "amber"] = "original"
    vignette: bool = False
    grain: bool = False
    fog: bool = False
    dust: bool = False
    light: bool = False
    whoosh: bool = False
    resolution: Literal[360, 720, 1080] = 720
    quality: Literal["standard", "high"] = "standard"
    music_percent: int = Field(default=5, ge=0, le=100)
    subtitles: bool = False
    font_size: int = Field(default=32, ge=18, le=52)
    position: Literal["top", "bottom"] = "bottom"
    allow_silence: bool = False


class GenerateRequest(BaseModel):
    refresh_speech: bool = False
    rebuild_scenes: bool = Field(default=False)
    visuals_only: bool = Field(default=False)


class ScriptGenerateRequest(BaseModel):
    topic: str = Field(min_length=3, max_length=200)
    style: StyleType = Field(default="cinematic")
    duration: int = Field(default=60, ge=15, le=180)
    tone: Literal["suspense", "dramatic", "investigative", "mythological"] = Field(
        default="suspense"
    )
    language: LanguageType = Field(default="te")


class ScenePreviewItem(BaseModel):
    scene_index: int
    title: str
    narration: str
    visual_prompt: str
    camera_motion: CameraMotionType
    mood: MoodType
    duration: float


class ScriptGenerateResponse(BaseModel):
    title: str
    script: str
    style: StyleType
    duration: int
    language: LanguageType
    tone: str
    provider: str
    estimated_scenes: int
    word_count: int


class ScenePreviewRequest(BaseModel):
    script: str = Field(min_length=10, max_length=5000)
    duration: int = Field(default=60, ge=15, le=180)
    style: StyleType = Field(default="cinematic")


class SceneResponse(BaseModel):
    id: str
    project_id: str
    scene_index: int
    title: str
    narration: str
    visual_prompt: str
    camera_motion: str
    mood: str
    duration: float
    image_url: str | None = None
    audio_url: str | None = None
    created_at: str
    updated_at: str


class GenerationJobResponse(BaseModel):
    id: str
    project_id: str
    status: str
    progress: int
    stage: str
    log: str
    started_at: str
    completed_at: str | None = None


class ProjectSummaryResponse(BaseModel):
    id: str
    title: str
    script: str
    duration: int
    style: str
    voice: str
    aspect_ratio: str
    language: str
    status: str
    progress: int
    stage: str
    error_message: str | None = None
    video_url: str | None = None
    audio_url: str | None = None
    thumbnail_url: str | None = None
    scene_count: int = 0
    created_at: str
    updated_at: str


class ProjectDetailResponse(ProjectSummaryResponse):
    captions_srt: str = ""
    scenes: list[SceneResponse] = Field(default_factory=list)
    latest_job: GenerationJobResponse | None = None


class ProjectStatusResponse(BaseModel):
    id: str
    status: str
    progress: int
    stage: str
    error_message: str | None = None
    video_url: str | None = None
    audio_url: str | None = None
    thumbnail_url: str | None = None
    scene_count: int = 0
    updated_at: str


class ProjectStatsResponse(BaseModel):
    total_projects: int
    ready_projects: int
    generating_projects: int
    draft_projects: int
    failed_projects: int
    total_scenes: int
    total_duration_seconds: int


class HealthResponse(BaseModel):
    status: str
    version: str
    database: str
    uptime_seconds: float
    capabilities: dict[str, object]
