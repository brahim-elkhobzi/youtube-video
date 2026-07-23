from __future__ import annotations

import sys

# Windows' legacy console codepage (cp1252) can't render emoji that LLM-generated
# titles/descriptions may include; force UTF-8 stdout/stderr so rich doesn't crash on them.
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import typer
from rich.console import Console
from rich.table import Table

from storyvid.pipeline import run_generate
from storyvid.run_context import RunContext
from storyvid.story.script_generator import generate_story_plan

app = typer.Typer(add_completion=False, help="Generate English-learning story videos for YouTube.")
console = Console()

VALID_CEFR_TOKENS = {"A1", "A2", "B1", "B2", "C1", "C2"}


def _validate_level(level: str) -> str:
    tokens = [t.strip().upper() for t in level.split("-") if t.strip()]
    if not tokens or any(t not in VALID_CEFR_TOKENS for t in tokens):
        raise typer.BadParameter(
            f"level must be one or two CEFR levels (A1, A2, B1, B2, C1, C2), e.g. 'A1' or 'A2-B1' (got '{level}')"
        )
    return "-".join(tokens)


@app.command()
def script(
    prompt: str = typer.Argument(..., help="Story topic/prompt"),
    level: str = typer.Option(None, help="CEFR level, e.g. A1, B1, or a range like A2-B1 (default: A2-B1)"),
) -> None:
    """Generate only the story script (title, scenes) - no audio/video."""
    if level:
        level = _validate_level(level)
    ctx = RunContext.create(prompt)
    console.print(f"[bold]Run:[/bold] {ctx.run_id}")
    console.print("Generating story script via OpenRouter...")

    plan = generate_story_plan(prompt, level=level)
    ctx.save_story_plan(plan)

    table = Table(title=plan.title)
    table.add_column("#")
    table.add_column("Narration")
    table.add_column("Words", justify="right")
    for s in plan.scenes:
        table.add_row(str(s.index), s.narration_text, str(len(s.narration_text.split())))
    console.print(table)
    console.print(f"[bold]Total words:[/bold] {plan.total_word_count}")
    console.print(f"[bold]Saved to:[/bold] {ctx.script_path}")


@app.command()
def generate(
    prompt: str = typer.Argument(..., help="Story topic/prompt"),
    privacy: str = typer.Option(None, help="YouTube privacy status: private, unlisted, or public"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Build the video but skip YouTube upload"),
    force_script: bool = typer.Option(False, "--force-script"),
    force_images: bool = typer.Option(False, "--force-images"),
    force_audio: bool = typer.Option(False, "--force-audio"),
    force_video: bool = typer.Option(False, "--force-video"),
    force_upload: bool = typer.Option(False, "--force-upload"),
    force_thumbnail: bool = typer.Option(False, "--force-thumbnail"),
    level: str = typer.Option(None, help="CEFR level, e.g. A1, B1, or a range like A2-B1 (default: A2-B1)"),
) -> None:
    """Generate a full story video from a prompt and upload it to YouTube."""
    if privacy and privacy not in {"private", "unlisted", "public"}:
        raise typer.BadParameter("privacy must be one of: private, unlisted, public")
    if level:
        level = _validate_level(level)

    run_generate(
        prompt=prompt,
        privacy_status=privacy,
        dry_run=dry_run,
        force_script=force_script,
        force_images=force_images,
        force_audio=force_audio,
        force_video=force_video,
        force_upload=force_upload,
        force_thumbnail=force_thumbnail,
        level=level,
    )


@app.command()
def resume(
    run_id: str = typer.Argument(..., help="Run ID (output/<run_id> directory name)"),
    privacy: str = typer.Option(None, help="YouTube privacy status: private, unlisted, or public"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Build the video but skip YouTube upload"),
) -> None:
    """Resume a previously started run, continuing from the first incomplete stage."""
    ctx = RunContext(run_id)
    plan = ctx.load_story_plan()
    if plan is None:
        raise typer.BadParameter(f"No script.json found for run '{run_id}' — cannot resume before M1.")

    run_generate(prompt=plan.prompt, privacy_status=privacy, dry_run=dry_run, run_id=run_id)


if __name__ == "__main__":
    app()
