from __future__ import annotations

from pathlib import Path

from rich.console import Console

from storyvid.reels.compositor import compose_reel_frame
from storyvid.reels.illustrator import generate_reel_illustration_png_bytes
from storyvid.reels.models import ReelPlan
from storyvid.reels.quotes import pick_quote
from storyvid.reels.run_context import ReelContext
from storyvid.reels.translator import translate_quote
from storyvid.reels.video import render_reel_clip
from storyvid.settings import settings

console = Console()


def run_reel(
    seed: str = "",
    music_path: str = "",
    duration_sec: float | None = None,
    quote_index: int | None = None,
    force_image: bool = False,
    force_video: bool = False,
    run_id: str | None = None,
) -> ReelContext:
    ctx = ReelContext(run_id) if run_id else ReelContext.create(seed)
    console.print(f"[bold]Reel run:[/bold] {ctx.run_id}")

    plan = ctx.load_plan()
    if plan is None:
        if run_id:
            raise RuntimeError(f"No reel.json found for run '{run_id}' - it doesn't exist yet.")
        quote = pick_quote(seed=seed or None, index=quote_index)
        console.print(f"Translating quote from {quote.book_title_en} ({quote.location})...")
        translated = translate_quote(quote)
        plan = ReelPlan(
            seed=seed,
            quote_english_source=quote.english_text,
            book_title_en=quote.book_title_en,
            book_title_ar=quote.book_title_ar,
            location=quote.location,
            quote_arabic=translated["quote_arabic"],
            attribution_arabic=translated["attribution_arabic"],
            image_prompt=translated["image_prompt"],
            music_path=music_path,
            duration_sec=duration_sec if duration_sec is not None else settings.reel_duration_sec,
        )
        ctx.save_plan(plan)
        console.print(f"[bold]{plan.book_title_en}[/bold] ({plan.location})")
    else:
        # Reusing an existing run (--run-id): let a newly-passed --music/--duration override
        # what was saved before, e.g. to swap in a real track without re-translating/re-illustrating.
        if music_path and music_path != plan.music_path:
            plan.music_path = music_path
            force_video = True
        if duration_sec is not None and duration_sec != plan.duration_sec:
            plan.duration_sec = duration_sec
            force_video = True

    if force_image or plan.illustration_status != "done" or not ctx.illustration_path.exists():
        console.print("Generating reel illustration...")
        try:
            illustration_bytes = generate_reel_illustration_png_bytes(plan.image_prompt)
        except Exception as e:
            console.print(f"[red]Illustration generation failed: {e}[/red]")
            plan.illustration_status = "failed"
            ctx.save_plan(plan)
            return ctx
        ctx.illustration_path.write_bytes(illustration_bytes)
        plan.illustration_path = str(ctx.illustration_path)
        plan.illustration_status = "done"
        ctx.save_plan(plan)
    else:
        console.print("[dim]Illustration already generated, skipping.[/dim]")

    if force_image or not ctx.composited_frame_path.exists():
        console.print("Compositing Arabic text onto illustration...")
        frame_bytes = compose_reel_frame(ctx.illustration_path.read_bytes(), plan.quote_arabic, plan.attribution_arabic)
        ctx.composited_frame_path.write_bytes(frame_bytes)
        plan.composited_frame_path = str(ctx.composited_frame_path)
        ctx.save_plan(plan)

    if force_image or force_video or plan.video_status != "done" or not ctx.final_video_path.exists():
        console.print("Rendering reel video (zoom + music)...")
        try:
            render_reel_clip(ctx.composited_frame_path, Path(plan.music_path), plan.duration_sec, ctx.final_video_path)
        except Exception as e:
            console.print(f"[red]Video render failed: {e}[/red]")
            plan.video_status = "failed"
            ctx.save_plan(plan)
            return ctx
        plan.video_path = str(ctx.final_video_path)
        plan.video_status = "done"
        ctx.save_plan(plan)
        console.print(f"[bold green]Reel ready:[/bold green] {ctx.final_video_path}")
    else:
        console.print("[dim]Reel video already rendered, skipping.[/dim]")

    return ctx
