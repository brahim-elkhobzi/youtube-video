from __future__ import annotations

from pathlib import Path

from rich.console import Console

from storyvid.audiobook.clip_render import LEAD_PAD_SEC, TRAIL_PAD_SEC, render_chunk_clip
from storyvid.audiobook.models import AudiobookPlan
from storyvid.audiobook.run_context import AudiobookContext
from storyvid.video.ffmpeg_utils import ffprobe_duration_sec, run_ffmpeg

console = Console()


def clip_total_duration(chunk_duration_sec: float) -> float:
    return chunk_duration_sec + LEAD_PAD_SEC + TRAIL_PAD_SEC


def _clip_is_valid(clip_path: Path) -> bool:
    """A killed ffmpeg process can leave a corrupt-but-existing file at the exact path the
    status check looks for - re-verify with ffprobe rather than trusting bare existence."""
    if not clip_path.exists():
        return False
    try:
        ffprobe_duration_sec(clip_path)
        return True
    except Exception:
        return False


def run_chunk_clip_stage(plan: AudiobookPlan, ctx: AudiobookContext, force: bool = False) -> list[int]:
    failed: list[int] = []
    for chunk in plan.chunks:
        clip_path = ctx.chunk_clip_path(chunk.index)
        if not force and chunk.clip_status == "done" and _clip_is_valid(clip_path):
            continue
        if chunk.audio_status != "done":
            raise RuntimeError(f"Chunk {chunk.index + 1} has no completed audio; run the TTS stage first.")
        console.print(f"Chunk {chunk.index + 1}/{len(plan.chunks)}: rendering clip...")
        try:
            render_chunk_clip(ctx.cover_path, chunk, ctx.chunk_ass_path(chunk.index), clip_path)
            chunk.clip_path = str(clip_path)
            chunk.clip_status = "done"
        except Exception as e:
            console.print(f"[red]Chunk {chunk.index + 1} clip render failed: {e}[/red]")
            chunk.clip_status = "failed"
            failed.append(chunk.index)
        ctx.save_plan(plan)
    return failed


def resolve_timeline(plan: AudiobookPlan) -> None:
    """Compute each chunk's absolute start offset in the final concatenated video, based on
    real rendered clip durations - mirrors video/assemble.py:resolve_timeline."""
    cursor = 0.0
    for chunk in plan.chunks:
        chunk.video_start_sec = cursor
        cursor += clip_total_duration(chunk.duration_sec)


def concat_clips(plan: AudiobookPlan, ctx: AudiobookContext) -> Path:
    lines = [f"file '{ctx.chunk_clip_path(c.index).resolve().as_posix()}'" for c in plan.chunks]
    ctx.filelist_path.write_text("\n".join(lines), encoding="utf-8")

    console.print("Concatenating chunk clips...")
    run_ffmpeg(
        ["-f", "concat", "-safe", "0", "-i", str(ctx.filelist_path), "-c", "copy", str(ctx.final_video_path)],
        description="final audiobook concat",
    )
    return ctx.final_video_path
