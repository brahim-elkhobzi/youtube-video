from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from storyvid.run_context import slugify
from storyvid.settings import settings
from storyvid.shadowing.models import ShadowingPlan


class ShadowingContext:
    def __init__(self, run_id: str):
        self.run_id = run_id
        self.root = settings.resolved_path(settings.output_dir) / "shadowing" / run_id
        self.root.mkdir(parents=True, exist_ok=True)

    @classmethod
    def create(cls, seed: str) -> "ShadowingContext":
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        return cls(f"{ts}-{slugify(seed or 'shadowing')}")

    @property
    def plan_path(self) -> Path:
        return self.root / "plan.json"

    @property
    def intro_path(self) -> Path:
        return self.root / "intro.mp4"

    @property
    def outro_path(self) -> Path:
        return self.root / "outro.mp4"

    @property
    def filelist_path(self) -> Path:
        return self.root / "filelist.txt"

    @property
    def final_video_path(self) -> Path:
        return self.root / "final.mp4"

    def phrase_intro_path(self, segment_index: int) -> Path:
        return self.root / f"phrase_{segment_index:02d}_intro.mp4"

    def movie_card_path(self, segment_index: int, clip_index: int) -> Path:
        return self.root / f"phrase_{segment_index:02d}_clip_{clip_index:02d}_card.mp4"

    def clip_path(self, segment_index: int, clip_index: int) -> Path:
        return self.root / f"phrase_{segment_index:02d}_clip_{clip_index:02d}.mp4"

    def clip_ass_path(self, segment_index: int, clip_index: int) -> Path:
        return self.root / f"phrase_{segment_index:02d}_clip_{clip_index:02d}.ass"

    def load_plan(self) -> ShadowingPlan | None:
        if self.plan_path.exists():
            return ShadowingPlan.model_validate_json(self.plan_path.read_text(encoding="utf-8"))
        return None

    def save_plan(self, plan: ShadowingPlan) -> None:
        self.plan_path.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
