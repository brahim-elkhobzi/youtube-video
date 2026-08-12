from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from storyvid.audiobook.models import AudiobookPlan
from storyvid.run_context import slugify
from storyvid.settings import settings


class AudiobookContext:
    def __init__(self, run_id: str):
        self.run_id = run_id
        self.root = settings.resolved_path(settings.output_dir) / "audiobook" / run_id
        self.audio_dir = self.root / "audio"
        self.timings_dir = self.root / "timings"
        self.clips_dir = self.root / "clips"
        for d in (self.root, self.audio_dir, self.timings_dir, self.clips_dir):
            d.mkdir(parents=True, exist_ok=True)

    @classmethod
    def create(cls, book_title: str) -> "AudiobookContext":
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        return cls(f"{ts}-{slugify(book_title or 'audiobook')}")

    @property
    def plan_path(self) -> Path:
        return self.root / "plan.json"

    @property
    def cover_path(self) -> Path:
        return self.root / "cover.png"

    @property
    def filelist_path(self) -> Path:
        return self.root / "filelist.txt"

    @property
    def final_video_path(self) -> Path:
        return self.root / "final.mp4"

    def chunk_audio_path(self, index: int) -> Path:
        return self.audio_dir / f"chunk_{index:04d}.wav"

    def chunk_alignment_path(self, index: int) -> Path:
        return self.timings_dir / f"chunk_{index:04d}.json"

    def chunk_ass_path(self, index: int) -> Path:
        return self.timings_dir / f"chunk_{index:04d}.ass"

    def chunk_clip_path(self, index: int) -> Path:
        return self.clips_dir / f"chunk_{index:04d}.mp4"

    def load_plan(self) -> AudiobookPlan | None:
        if self.plan_path.exists():
            return AudiobookPlan.model_validate_json(self.plan_path.read_text(encoding="utf-8"))
        return None

    def save_plan(self, plan: AudiobookPlan) -> None:
        self.plan_path.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
