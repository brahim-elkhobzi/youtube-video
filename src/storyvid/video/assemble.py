from __future__ import annotations

from pathlib import Path

from rich.console import Console

from storyvid.models import StoryPlan
from storyvid.run_context import RunContext
from storyvid.video.ffmpeg_utils import run_ffmpeg
from storyvid.video.kenburns import LEAD_PAD_SEC, TRAIL_PAD_SEC, render_scene_clip

console = Console()


def clip_total_duration(scene_duration_sec: float) -> float:
    return scene_duration_sec + LEAD_PAD_SEC + TRAIL_PAD_SEC


def render_all_scene_clips(plan: StoryPlan, ctx: RunContext, force: bool = False) -> None:
    for scene in plan.scenes:
        clip_path = ctx.scene_clip_path(scene.index)
        if not force and clip_path.exists():
            console.print(f"[dim]Scene {scene.index}: clip already rendered, skipping[/dim]")
            continue
        if scene.image_status != "done" or scene.audio_status != "done":
            raise RuntimeError(
                f"Scene {scene.index} is missing a completed image or audio asset; "
                f"run the images/tts stages first."
            )
        console.print(f"Scene {scene.index}: rendering Ken Burns clip...")
        render_scene_clip(
            image_path=Path(scene.image_path),
            audio_path=Path(scene.audio_path),
            audio_duration_sec=scene.duration_sec,
            scene_index=scene.index,
            output_path=clip_path,
        )


def resolve_timeline(plan: StoryPlan) -> None:
    """Compute each scene's absolute start offset (clip start, including lead padding)
    in the final concatenated video, based on real rendered clip durations."""
    cursor = 0.0
    for scene in plan.scenes:
        scene.video_start_sec = cursor
        cursor += clip_total_duration(scene.duration_sec)


def _escape_ffmpeg_filter_path(path: Path) -> str:
    p = str(path.resolve()).replace("\\", "/")
    p = p.replace(":", "\\:")
    return p


def burn_in_captions(ctx: RunContext) -> Path:
    console.print("Burning in captions (final encode)...")
    ass_arg = _escape_ffmpeg_filter_path(ctx.captions_path)
    run_ffmpeg(
        [
            "-i",
            str(ctx.assembled_no_captions_path),
            "-vf",
            f"ass='{ass_arg}'",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-preset",
            "medium",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(ctx.final_video_path),
        ],
        description="subtitle burn-in",
    )
    return ctx.final_video_path


def concat_clips(plan: StoryPlan, ctx: RunContext) -> Path:
    filelist_path = ctx.video_dir / "filelist.txt"
    lines = [f"file '{ctx.scene_clip_path(s.index).resolve().as_posix()}'" for s in plan.scenes]
    filelist_path.write_text("\n".join(lines), encoding="utf-8")

    console.print("Concatenating scene clips...")
    run_ffmpeg(
        [
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(filelist_path),
            "-c",
            "copy",
            str(ctx.assembled_no_captions_path),
        ],
        description="scene concat",
    )
    return ctx.assembled_no_captions_path
