from __future__ import annotations

from pydantic import BaseModel, Field

from storyvid.models import StageStatus, WordTiming


class PublicDomainBook(BaseModel):
    gutenberg_id: int
    title: str
    author: str
    year: int  # original publication year
    source_url: str  # https://www.gutenberg.org/ebooks/{id} - audit trail for the PD claim
    verification_note: str = ""
    illustration_url: str | None = None  # real illustration bundled with Gutenberg's own edition
    # of this book (not a modern publisher cover - see book_library.py's module docstring for
    # why that distinction matters). None means no confirmed illustration for this title -
    # cover_card.py falls back to a plain generated text card.


class BookChunk(BaseModel):
    index: int
    text: str  # exact text sent to TTS - single source of truth for alignment + captions
    word_count: int
    audio_status: str = "pending"  # pending|done|failed
    audio_path: str | None = None
    duration_sec: float | None = None
    word_timings: list[WordTiming] = Field(default_factory=list)
    clip_status: str = "pending"  # pending|done|failed
    clip_path: str | None = None
    video_start_sec: float | None = None


class AudiobookPlan(BaseModel):
    gutenberg_id: int
    title: str  # book title
    author: str
    chapter_index: int  # which detected chapter this run narrates (1-indexed)
    chapter_title: str  # e.g. "Chapter 3" or the book's own heading text
    voice: str
    chunks: list[BookChunk] = Field(default_factory=list)
    cover_card: StageStatus = Field(default_factory=StageStatus)
    assembly: StageStatus = Field(default_factory=StageStatus)
    upload: StageStatus = Field(default_factory=StageStatus)
    cover_card_path: str | None = None
    final_video_path: str | None = None
    youtube_video_id: str | None = None
    youtube_url: str | None = None

    @property
    def total_word_count(self) -> int:
        return sum(c.word_count for c in self.chunks)
