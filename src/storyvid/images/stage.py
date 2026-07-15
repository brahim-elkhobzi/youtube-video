from __future__ import annotations

from rich.console import Console

from storyvid.images.colab_image_client import generate_image_png_bytes
from storyvid.models import StoryPlan
from storyvid.run_context import RunContext

console = Console()


def run_images_stage(plan: StoryPlan, ctx: RunContext, force: bool = False) -> list[int]:
    """Generate scene images. Returns the list of scene indices that failed."""
    failed_indices: list[int] = []

    for scene in plan.scenes:
        image_path = ctx.scene_image_path(scene.index)
        if not force and scene.image_status == "done" and image_path.exists():
            console.print(f"[dim]Scene {scene.index}: image already generated, skipping[/dim]")
            continue

        console.print(f"Scene {scene.index}: generating illustration...")
        if not scene.image_prompt:
            raise RuntimeError(f"Scene {scene.index} has no image_prompt; run script generation first")

        try:
            png_bytes = generate_image_png_bytes(scene.image_prompt)
        except Exception as e:
            console.print(f"[red]Scene {scene.index}: image generation failed: {e}[/red]")
            scene.image_status = "failed"
            failed_indices.append(scene.index)
            continue

        image_path.write_bytes(png_bytes)
        scene.image_path = str(image_path)
        scene.image_status = "done"

    ctx.save_story_plan(plan)

    if failed_indices:
        console.print(
            f"[yellow]{len(failed_indices)} scene(s) failed image generation: {failed_indices}. "
            f"Re-run with the same run (add --force-images if needed) once fixed.[/yellow]"
        )
    return failed_indices
