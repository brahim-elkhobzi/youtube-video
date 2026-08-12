from __future__ import annotations

import sys
from pathlib import Path

# Windows' legacy console codepage (cp1252) can't render emoji that LLM-generated
# titles/descriptions may include; force UTF-8 stdout/stderr so rich doesn't crash on them.
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import typer
from rich.console import Console
from rich.table import Table

from storyvid.audiobook.pipeline import list_chapters, run_audiobook
from storyvid.pipeline import run_generate
from storyvid.reels.pipeline import run_reel
from storyvid.run_context import RunContext
from storyvid.shadowing.pipeline import run_shadowing
from storyvid.shadowing.repeat_pipeline import run_shadow_repeat
from storyvid.shadowing.scene_pipeline import run_shadow_scene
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
    speed: float = typer.Option(None, "--speed", help="Narration speed multiplier, e.g. 0.85 for slower/clearer (default: 1.0)"),
) -> None:
    """Generate a full story video from a prompt and upload it to YouTube."""
    if privacy and privacy not in {"private", "unlisted", "public"}:
        raise typer.BadParameter("privacy must be one of: private, unlisted, public")
    if level:
        level = _validate_level(level)
    if speed is not None and not (0.5 <= speed <= 1.5):
        raise typer.BadParameter("speed must be between 0.5 and 1.5 (Kokoro's supported range)")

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
        speed=speed,
    )


@app.command()
def reel(
    seed: str = typer.Argument("", help="Optional theme keyword (e.g. 'suffering', 'freedom'); random quote if omitted"),
    music: str = typer.Option(..., "--music", help="Path to your royalty-free background music file"),
    duration: float = typer.Option(None, "--duration", help="Reel duration in seconds (default: 18)"),
    quote_index: int = typer.Option(None, "--quote-index", help="Pick a specific quote by index instead of randomly"),
    force_image: bool = typer.Option(False, "--force-image"),
    force_video: bool = typer.Option(False, "--force-video"),
    run_id: str = typer.Option(None, "--run-id", help="Reuse an existing reel run (e.g. to swap in new music) instead of creating a new one"),
) -> None:
    """Generate a vertical Arabic Dostoevsky-quote Reel: illustration + text + your music.

    No narration, no auto-posting to Instagram - produces a local .mp4 you post yourself.
    """
    music_path = Path(music)
    if not music_path.exists():
        raise typer.BadParameter(f"Music file not found: {music_path}")

    run_reel(
        seed=seed,
        music_path=str(music_path),
        duration_sec=duration,
        quote_index=quote_index,
        force_image=force_image,
        force_video=force_video,
        run_id=run_id,
    )


@app.command()
def shadow(
    phrase: list[str] = typer.Option(
        [], "--phrase", help="Specific phrase(s) to include; the curated phrase bank fills any remaining slots up to --phrases"
    ),
    phrases: int = typer.Option(5, "--phrases", help="Number of phrases in the video"),
    clips_per_phrase: int = typer.Option(3, "--clips-per-phrase", help="Movie clips per phrase"),
    seed: str = typer.Option("", "--seed", help="Optional seed for auto-picked phrases (reproducible selection)"),
    run_id: str = typer.Option(None, "--run-id", help="Resume an existing shadowing run instead of creating a new one"),
    force_render: bool = typer.Option(False, "--force-render", help="Re-render clips even if already done"),
    force_titlecard: bool = typer.Option(False, "--force-titlecard", help="Re-render title cards even if already done"),
) -> None:
    """Generate a movie-shadowing English lesson: N phrases, each shown in public-domain movie clips.

    Clips are sourced only from public-domain films on archive.org (see
    src/storyvid/shadowing/film_library.py) - no YouTube downloads, no arbitrary scraping.
    Produces a local .mp4 you post yourself; no auto-upload.
    """
    run_shadowing(
        phrases=list(phrase),
        seed=seed,
        num_phrases=phrases,
        clips_per_phrase=clips_per_phrase,
        run_id=run_id,
        force_render=force_render,
        force_titlecard=force_titlecard,
    )


@app.command(name="shadow-scene")
def shadow_scene(
    film: str = typer.Argument(..., help="Film to use - title (partial match ok) or archive.org id, from the curated library"),
    window_sec: float = typer.Option(None, "--window-sec", help="Length of the scene window in seconds (default: 300 = 5 minutes)"),
    speed: list[float] = typer.Option(
        [], "--speed", help="Repeatable, one per repeat in order, e.g. --speed 0.75 --speed 0.75 --speed 1.0 (default: 0.75 0.75 1.0)"
    ),
    run_id: str = typer.Option(None, "--run-id", help="Resume an existing shadow-scene run instead of creating a new one"),
    force_render: bool = typer.Option(False, "--force-render", help="Re-render clips even if already done"),
    force_titlecard: bool = typer.Option(False, "--force-titlecard", help="Re-render title/movie cards even if already done"),
    privacy: str = typer.Option(None, "--privacy", help="Upload to YouTube with this privacy status: private, unlisted, or public (omit to skip upload)"),
) -> None:
    """Take one continuous dialogue-dense scene from a public-domain movie, caption each line,
    and play it repeated several times (default: slow, slow, normal) - a shadowing drill over
    one real scene, not a cross-movie phrase comparison (that's the `shadow` command).
    """
    for s in speed:
        if not (0.1 <= s <= 2.0):
            raise typer.BadParameter(f"--speed values must be between 0.1 and 2.0 (got {s})")
    if privacy and privacy not in {"private", "unlisted", "public"}:
        raise typer.BadParameter("privacy must be one of: private, unlisted, public")
    run_shadow_scene(
        film_query=film,
        run_id=run_id,
        window_sec=window_sec,
        speeds=list(speed),
        force_render=force_render,
        force_titlecard=force_titlecard,
        privacy_status=privacy,
    )


@app.command(name="shadow-repeat")
def shadow_repeat(
    film: str = typer.Argument(..., help="Film to use - title (partial match ok) or archive.org id, from the curated library"),
    phrases: int = typer.Option(5, "--phrases", help="Number of phrases, picked from anywhere in the film"),
    speed: list[float] = typer.Option(
        [], "--speed", help="Repeatable, one per repeat in order, e.g. --speed 0.75 --speed 0.75 --speed 1.0 (default: 0.75 0.75 1.0)"
    ),
    run_id: str = typer.Option(None, "--run-id", help="Resume an existing shadow-repeat run instead of creating a new one"),
    force_render: bool = typer.Option(False, "--force-render", help="Re-render clips even if already done"),
    force_titlecard: bool = typer.Option(False, "--force-titlecard", help="Re-render title/movie cards even if already done"),
) -> None:
    """Pick N phrases from anywhere in one public-domain movie and repeat each one several
    times (default: slow, slow, normal) - unlike shadow-scene, phrases aren't confined to one
    continuous window, and unlike shadow, they all come from a single film you choose.
    """
    for s in speed:
        if not (0.1 <= s <= 2.0):
            raise typer.BadParameter(f"--speed values must be between 0.1 and 2.0 (got {s})")
    run_shadow_repeat(
        film_query=film,
        run_id=run_id,
        num_phrases=phrases,
        speeds=list(speed),
        force_render=force_render,
        force_titlecard=force_titlecard,
    )


@app.command()
def audiobook(
    book: str = typer.Argument(..., help="Book to narrate - title (partial match ok) or Gutenberg id, from the curated public-domain library"),
    chapter: int = typer.Option(None, "--chapter", help="Which detected chapter to narrate (1-indexed). Required unless --list-chapters."),
    list_chapters_flag: bool = typer.Option(False, "--list-chapters", help="Print the book's detected chapters and exit - no TTS, no video"),
    voice: str = typer.Option(None, "--voice", help="Gemini TTS voice name (default: settings.gemini_tts_voice)"),
    run_id: str = typer.Option(None, "--run-id", help="Resume an existing audiobook run instead of creating a new one"),
    force_audio: bool = typer.Option(False, "--force-audio"),
    force_clips: bool = typer.Option(False, "--force-clips"),
    force_cover: bool = typer.Option(False, "--force-cover"),
    force_assembly: bool = typer.Option(False, "--force-assembly"),
    max_chunks: int = typer.Option(None, "--max-chunks", help="Debug/smoke-test only: cap the number of chunks on a NEW run"),
    privacy: str = typer.Option(None, "--privacy", help="Upload to YouTube with this privacy status: private, unlisted, or public (omit to skip upload)"),
) -> None:
    """Generate a long-form AI-narrated audiobook video for one chapter of a public-domain book
    (Project Gutenberg): static title-card background, burned-in captions. Sourced only from the
    curated public-domain library (src/storyvid/audiobook/book_library.py).
    """
    if list_chapters_flag:
        list_chapters(book)
        return
    if chapter is None:
        raise typer.BadParameter("--chapter is required (or pass --list-chapters to see what's available)")
    if privacy and privacy not in {"private", "unlisted", "public"}:
        raise typer.BadParameter("privacy must be one of: private, unlisted, public")
    run_audiobook(
        book_query=book,
        chapter=chapter,
        voice=voice,
        run_id=run_id,
        force_audio=force_audio,
        force_clips=force_clips,
        force_cover=force_cover,
        force_assembly=force_assembly,
        max_chunks=max_chunks,
        privacy_status=privacy,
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
