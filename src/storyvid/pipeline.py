from __future__ import annotations

from rich.console import Console

from storyvid.images.stage import run_images_stage
from storyvid.models import StoryPlan
from storyvid.run_context import RunContext
from storyvid.story.script_generator import generate_story_plan
from storyvid.subtitles.ass_builder import build_ass_content
from storyvid.thumbnail.stage import run_thumbnail_stage
from storyvid.tts.stage import run_tts_stage
from storyvid.video.assemble import burn_in_captions, concat_clips, render_all_scene_clips, resolve_timeline
from storyvid.video.ffmpeg_utils import check_ffmpeg_available
from storyvid.youtube.description_builder import build_final_description
from storyvid.youtube.uploader import run_upload_stage

console = Console()

# Very rough per-unit cost estimate, purely for the running total the CLI prints.
# Narration + images (Kokoro/SDXL on Colab) and video assembly (local ffmpeg) are free.
COST_PER_SCRIPT_CALL_USD = 0.10


def ensure_script(ctx: RunContext, prompt: str, force: bool = False, level: str | None = None) -> StoryPlan:
    if not force:
        existing = ctx.load_story_plan()
        if existing is not None:
            console.print("[dim]Script already generated for this run, skipping.[/dim]")
            return existing

    console.print("Generating story script via OpenRouter...")
    plan = generate_story_plan(prompt, level=level)
    ctx.save_story_plan(plan)
    console.print(f"[bold]{plan.title}[/bold] — {plan.total_word_count} words across {len(plan.scenes)} scenes")
    return plan


def build_video(plan: StoryPlan, ctx: RunContext, force_video: bool = False) -> None:
    check_ffmpeg_available()

    render_all_scene_clips(plan, ctx, force=force_video)
    resolve_timeline(plan)
    ctx.save_story_plan(plan)

    ass_content = build_ass_content(plan)
    ctx.captions_path.write_text(ass_content, encoding="utf-8")

    if force_video or not ctx.assembled_no_captions_path.exists():
        concat_clips(plan, ctx)

    if force_video or not ctx.final_video_path.exists():
        burn_in_captions(ctx)

    console.print(f"[bold green]Video ready:[/bold green] {ctx.final_video_path}")


def print_cost_estimate() -> None:
    console.print(f"[dim]Rough cost estimate for this video: ~${COST_PER_SCRIPT_CALL_USD:.2f}[/dim]")


def run_generate(
    prompt: str,
    privacy_status: str | None = None,
    dry_run: bool = False,
    force_script: bool = False,
    force_images: bool = False,
    force_audio: bool = False,
    force_video: bool = False,
    force_upload: bool = False,
    force_thumbnail: bool = False,
    level: str | None = None,
    speed: float | None = None,
    run_id: str | None = None,
) -> RunContext:
    ctx = RunContext(run_id) if run_id else RunContext.create(prompt)
    console.print(f"[bold]Run ID:[/bold] {ctx.run_id}")

    plan = ensure_script(ctx, prompt, force=force_script, level=level)
    print_cost_estimate()

    failed_images = run_images_stage(plan, ctx, force=force_images)
    if failed_images:
        console.print("[red]Stopping: fix the image failures above, then re-run this same run to retry.[/red]")
        return ctx

    # A thumbnail is a nice-to-have on top of an already-successful video, not a blocking
    # stage - a failure here (or a script missing the thumbnail fields) shouldn't stop the run.
    run_thumbnail_stage(plan, ctx, force=force_thumbnail)
    ctx.save_story_plan(plan)

    failed_scenes = run_tts_stage(plan, ctx, force=force_audio, speed=speed)
    if failed_scenes:
        console.print("[red]Stopping: fix the narration failures above, then re-run this same run to retry.[/red]")
        return ctx

    build_video(plan, ctx, force_video=force_video)

    if dry_run:
        console.print("[yellow]--dry-run set: skipping YouTube upload.[/yellow]")
        console.print("[dim]Description that would be uploaded:[/dim]")
        console.print(build_final_description(plan))
        return ctx

    run_upload_stage(plan, ctx, privacy_status=privacy_status, force=force_upload)
    return ctx
