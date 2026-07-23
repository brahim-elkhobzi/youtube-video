from __future__ import annotations

from rich.console import Console

from storyvid.images.colab_image_client import generate_image_png_bytes
from storyvid.models import StoryPlan
from storyvid.run_context import RunContext
from storyvid.thumbnail.compositor import compose_thumbnail

console = Console()


def run_thumbnail_stage(plan: StoryPlan, ctx: RunContext, force: bool = False) -> bool:
    """Generate a dedicated hero image and overlay title text for the YouTube thumbnail.

    Returns True on success. A failure here does not stop the rest of the pipeline: the
    video itself matters more than a custom thumbnail, so callers should warn and continue.
    """
    if not force and plan.thumbnail_status == "done" and ctx.thumbnail_path.exists():
        console.print("[dim]Thumbnail already generated, skipping.[/dim]")
        return True

    if not plan.thumbnail_image_prompt or not plan.thumbnail_title:
        console.print("[yellow]Script has no thumbnail_title/thumbnail_image_prompt; skipping thumbnail.[/yellow]")
        plan.thumbnail_status = "failed"
        return False

    console.print("Generating thumbnail illustration...")
    hero_prompt = (
        f"{plan.style_bible}. Dramatic cinematic close-up, movie-poster composition: "
        f"{plan.thumbnail_image_prompt}. High contrast, eye-catching thumbnail lighting."
    )

    try:
        hero_bytes = generate_image_png_bytes(hero_prompt)
        thumbnail_bytes = compose_thumbnail(hero_bytes, plan.thumbnail_title, plan.level)
    except Exception as e:
        console.print(f"[red]Thumbnail generation failed: {e}[/red]")
        plan.thumbnail_status = "failed"
        return False

    ctx.thumbnail_path.write_bytes(thumbnail_bytes)
    plan.thumbnail_path = str(ctx.thumbnail_path)
    plan.thumbnail_status = "done"
    console.print(f"[bold green]Thumbnail ready:[/bold green] {ctx.thumbnail_path}")
    return True
