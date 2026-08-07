from __future__ import annotations

from pydantic import BaseModel, Field


class WordTiming(BaseModel):
    word: str
    start: float  # seconds, relative to the start of the containing audio/video clip
    end: float


class Scene(BaseModel):
    index: int
    narration_text: str
    image_prompt_subject: str = ""
    image_prompt: str | None = None  # style_bible + narration-relevant visual description
    image_path: str | None = None
    audio_path: str | None = None
    duration_sec: float | None = None
    word_timings: list[WordTiming] = Field(default_factory=list)
    video_start_sec: float | None = None
    image_status: str = "pending"  # pending|done|failed
    audio_status: str = "pending"  # pending|done|failed
    chapter_title: str = ""  # short YouTube chapter label for this scene's moment in the story


class StoryPlan(BaseModel):
    prompt: str
    title: str
    description: str
    tags: list[str] = Field(default_factory=list)
    seo_hashtags: list[str] = Field(default_factory=list)  # bare keywords, no "#", appended at upload time
    level: str = "A2-B1"  # CEFR level this script was written for (e.g. "A1", "A2-B1", "B1")
    style_bible: str = ""
    thumbnail_title: str = ""
    thumbnail_image_prompt: str = ""
    thumbnail_path: str | None = None
    thumbnail_status: str = "pending"  # pending|done|failed
    target_minutes_min: float
    target_minutes_max: float
    target_wpm: int
    scenes: list[Scene] = Field(default_factory=list)

    @property
    def total_word_count(self) -> int:
        return sum(len(s.narration_text.split()) for s in self.scenes)


class StageStatus(BaseModel):
    status: str = "pending"  # pending|done|failed
    detail: str | None = None


class RunState(BaseModel):
    run_id: str
    prompt: str
    script: StageStatus = Field(default_factory=StageStatus)
    images: StageStatus = Field(default_factory=StageStatus)
    audio: StageStatus = Field(default_factory=StageStatus)
    timeline: StageStatus = Field(default_factory=StageStatus)
    subtitles: StageStatus = Field(default_factory=StageStatus)
    assembly: StageStatus = Field(default_factory=StageStatus)
    captions_burn: StageStatus = Field(default_factory=StageStatus)
    upload: StageStatus = Field(default_factory=StageStatus)
    estimated_cost_usd: float = 0.0
    youtube_video_id: str | None = None
