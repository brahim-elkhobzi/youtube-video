from __future__ import annotations

import json

from rich.console import Console

from storyvid.models import Scene, StoryPlan
from storyvid.run_context import RunContext
from storyvid.tts.alignment import align_scene_audio
from storyvid.tts.colab_client import synthesize_wav_bytes
from storyvid.video.ffmpeg_utils import ffprobe_duration_sec

console = Console()


def synthesize_scene(scene: Scene, ctx: RunContext, speed: float | None = None) -> None:
    audio_path = ctx.scene_audio_path(scene.index)
    alignment_path = ctx.scene_alignment_path(scene.index)

    audio_bytes = synthesize_wav_bytes(scene.narration_text, speed=speed)
    audio_path.write_bytes(audio_bytes)

    duration = ffprobe_duration_sec(audio_path)
    word_timings = align_scene_audio(audio_path, scene.narration_text, duration)
    alignment_path.write_text(
        json.dumps([w.model_dump() for w in word_timings], indent=2), encoding="utf-8"
    )

    scene.audio_path = str(audio_path)
    scene.word_timings = word_timings
    scene.duration_sec = duration
    scene.audio_status = "done"


def run_tts_stage(plan: StoryPlan, ctx: RunContext, force: bool = False, speed: float | None = None) -> list[int]:
    """Generate scene narration. Returns the list of scene indices that failed."""
    failed_indices: list[int] = []

    for scene in plan.scenes:
        audio_path = ctx.scene_audio_path(scene.index)
        if not force and scene.audio_status == "done" and audio_path.exists():
            console.print(f"[dim]Scene {scene.index}: audio already generated, skipping[/dim]")
            continue
        console.print(f"Scene {scene.index}: generating narration ({len(scene.narration_text.split())} words)...")
        try:
            synthesize_scene(scene, ctx, speed=speed)
        except Exception as e:
            scene.audio_status = "failed"
            console.print(f"[red]Scene {scene.index}: TTS failed: {e}[/red]")
            failed_indices.append(scene.index)

    ctx.save_story_plan(plan)

    if failed_indices:
        console.print(
            f"[yellow]{len(failed_indices)} scene(s) failed narration: {failed_indices}. "
            f"Re-run with the same run (add --force-audio if needed) once fixed.[/yellow]"
        )
        return failed_indices

    total_duration = sum(s.duration_sec or 0 for s in plan.scenes)
    total_minutes = total_duration / 60
    console.print(f"[bold]Total narration duration:[/bold] {total_minutes:.2f} min")
    if not (plan.target_minutes_min * 0.85 <= total_minutes <= plan.target_minutes_max * 1.15):
        console.print(
            f"[yellow]Warning: actual narration duration ({total_minutes:.2f} min) is well outside "
            f"the target range ({plan.target_minutes_min}-{plan.target_minutes_max} min).[/yellow]"
        )
    return failed_indices
