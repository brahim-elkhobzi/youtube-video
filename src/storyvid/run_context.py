from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from storyvid.models import RunState, StoryPlan
from storyvid.settings import settings


def slugify(text: str, max_len: int = 40) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:max_len].strip("-") or "story"


class RunContext:
    def __init__(self, run_id: str):
        self.run_id = run_id
        self.root = settings.resolved_path(settings.output_dir) / run_id
        self.images_dir = self.root / "images"
        self.audio_dir = self.root / "audio"
        self.timings_dir = self.root / "timings"
        self.video_dir = self.root / "video"
        for d in (self.root, self.images_dir, self.audio_dir, self.timings_dir, self.video_dir):
            d.mkdir(parents=True, exist_ok=True)

    @classmethod
    def create(cls, prompt: str) -> "RunContext":
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        run_id = f"{ts}-{slugify(prompt)}"
        return cls(run_id)

    # --- paths ---
    @property
    def script_path(self) -> Path:
        return self.root / "script.json"

    @property
    def state_path(self) -> Path:
        return self.root / "state.json"

    @property
    def captions_path(self) -> Path:
        return self.root / "captions.ass"

    @property
    def assembled_no_captions_path(self) -> Path:
        return self.video_dir / "assembled_no_captions.mp4"

    @property
    def final_video_path(self) -> Path:
        return self.video_dir / "final.mp4"

    @property
    def upload_result_path(self) -> Path:
        return self.root / "upload_result.json"

    @property
    def thumbnail_path(self) -> Path:
        return self.root / "thumbnail.jpg"

    def scene_image_path(self, index: int) -> Path:
        return self.images_dir / f"scene_{index:02d}.png"

    def scene_audio_path(self, index: int) -> Path:
        return self.audio_dir / f"scene_{index:02d}.wav"

    def scene_alignment_path(self, index: int) -> Path:
        return self.timings_dir / f"scene_{index:02d}.json"

    def scene_clip_path(self, index: int) -> Path:
        return self.video_dir / f"scene_{index:02d}.mp4"

    # --- state ---
    def load_state(self) -> RunState:
        if self.state_path.exists():
            return RunState.model_validate_json(self.state_path.read_text(encoding="utf-8"))
        return RunState(run_id=self.run_id, prompt="")

    def save_state(self, state: RunState) -> None:
        self.state_path.write_text(state.model_dump_json(indent=2), encoding="utf-8")

    # --- story plan ---
    def load_story_plan(self) -> StoryPlan | None:
        if self.script_path.exists():
            return StoryPlan.model_validate_json(self.script_path.read_text(encoding="utf-8"))
        return None

    def save_story_plan(self, plan: StoryPlan) -> None:
        self.script_path.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
