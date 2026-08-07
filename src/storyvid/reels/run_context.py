from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from storyvid.reels.models import ReelPlan
from storyvid.run_context import slugify
from storyvid.settings import settings


class ReelContext:
    def __init__(self, run_id: str):
        self.run_id = run_id
        self.root = settings.resolved_path(settings.output_dir) / "reels" / run_id
        self.root.mkdir(parents=True, exist_ok=True)

    @classmethod
    def create(cls, seed: str) -> "ReelContext":
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        return cls(f"{ts}-{slugify(seed or 'dostoevsky')}")

    @property
    def plan_path(self) -> Path:
        return self.root / "reel.json"

    @property
    def illustration_path(self) -> Path:
        return self.root / "illustration.png"

    @property
    def composited_frame_path(self) -> Path:
        return self.root / "reel_frame.png"

    @property
    def final_video_path(self) -> Path:
        return self.root / "reel.mp4"

    def load_plan(self) -> ReelPlan | None:
        if self.plan_path.exists():
            return ReelPlan.model_validate_json(self.plan_path.read_text(encoding="utf-8"))
        return None

    def save_plan(self, plan: ReelPlan) -> None:
        self.plan_path.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
