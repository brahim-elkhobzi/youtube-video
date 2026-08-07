from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from storyvid.run_context import slugify
from storyvid.settings import settings
from storyvid.shadowing.models import ScenePlan


class SceneContext:
    def __init__(self, run_id: str):
        self.run_id = run_id
        self.root = settings.resolved_path(settings.output_dir) / "shadow_scene" / run_id
        self.root.mkdir(parents=True, exist_ok=True)

    @classmethod
    def create(cls, film_query: str) -> "SceneContext":
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        return cls(f"{ts}-{slugify(film_query or 'scene')}")

    @property
    def plan_path(self) -> Path:
        return self.root / "plan.json"

    @property
    def intro_path(self) -> Path:
        return self.root / "intro.mp4"

    @property
    def movie_card_path(self) -> Path:
        return self.root / "movie_card.mp4"

    @property
    def outro_path(self) -> Path:
        return self.root / "outro.mp4"

    @property
    def filelist_path(self) -> Path:
        return self.root / "filelist.txt"

    @property
    def final_video_path(self) -> Path:
        return self.root / "final.mp4"

    def phrase_clip_path(self, index: int, repeat_index: int) -> Path:
        return self.root / f"phrase_{index:03d}_repeat_{repeat_index:02d}.mp4"

    def phrase_ass_path(self, index: int, repeat_index: int) -> Path:
        return self.root / f"phrase_{index:03d}_repeat_{repeat_index:02d}.ass"

    def phrase_stress_path(self, index: int) -> Path:
        return self.root / f"phrase_{index:03d}_stress.mp4"

    def load_plan(self) -> ScenePlan | None:
        if self.plan_path.exists():
            return ScenePlan.model_validate_json(self.plan_path.read_text(encoding="utf-8"))
        return None

    def save_plan(self, plan: ScenePlan) -> None:
        self.plan_path.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
