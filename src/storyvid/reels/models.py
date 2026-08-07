from __future__ import annotations

from pydantic import BaseModel, Field


class SourceQuote(BaseModel):
    english_text: str
    book_title_en: str
    book_title_ar: str  # canonical published title, hardcoded - never LLM-translated
    location: str  # e.g. "Part 1, Chapter 2" - for human verifiability
    themes: list[str] = Field(default_factory=list)


class ReelPlan(BaseModel):
    seed: str
    quote_english_source: str
    book_title_en: str
    book_title_ar: str
    location: str
    quote_arabic: str = ""
    attribution_arabic: str = ""
    translation_note: str = "AI-assisted translation; not an official published Arabic edition"
    image_prompt: str = ""
    music_path: str
    duration_sec: float
    illustration_path: str | None = None
    illustration_status: str = "pending"  # pending|done|failed
    composited_frame_path: str | None = None
    video_path: str | None = None
    video_status: str = "pending"  # pending|done|failed
