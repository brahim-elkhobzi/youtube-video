from __future__ import annotations

from rich.console import Console
from rich.table import Table

from storyvid.audiobook import chunker
from storyvid.audiobook.assemble import concat_clips, resolve_timeline, run_chunk_clip_stage
from storyvid.audiobook.book_library import find_book
from storyvid.audiobook.cover_card import compose_cover_card
from storyvid.audiobook.models import AudiobookPlan, BookChunk
from storyvid.audiobook.run_context import AudiobookContext
from storyvid.audiobook.text_cache import ensure_book_text_downloaded, ensure_illustration_downloaded
from storyvid.audiobook.tts_stage import run_chunk_tts_stage
from storyvid.audiobook.youtube_meta import build_audiobook_description, build_audiobook_tags, build_audiobook_title
from storyvid.settings import settings
from storyvid.youtube.uploader import upload_video_raw

console = Console()


def list_chapters(book_query: str) -> None:
    """Fetch+parse a book's text and print its detected chapters, without touching TTS - lets
    a user check what's available before committing to a full render."""
    book = find_book(book_query)
    console.print(f"Fetching text for {book.title} by {book.author}...")
    text_path = ensure_book_text_downloaded(book)
    body = chunker.strip_gutenberg_boilerplate(text_path.read_text(encoding="utf-8"))
    chapters = chunker.split_into_chapters(body)

    if not chapters:
        console.print(
            f"[red]No chapters detected in {book.title} - heading detection may need tuning "
            f"for this title's specific formatting.[/red]"
        )
        return

    table = Table(title=f"{book.title} by {book.author}")
    table.add_column("#")
    table.add_column("Heading")
    table.add_column("Words", justify="right")
    for ch in chapters:
        table.add_row(str(ch.index), ch.title, str(len(ch.body.split())))
    console.print(table)


def run_audiobook(
    book_query: str,
    chapter: int,
    voice: str | None = None,
    run_id: str | None = None,
    force_audio: bool = False,
    force_clips: bool = False,
    force_cover: bool = False,
    force_assembly: bool = False,
    max_chunks: int | None = None,
    privacy_status: str | None = None,
) -> AudiobookContext:
    ctx = AudiobookContext(run_id) if run_id else AudiobookContext.create(f"{book_query}-ch{chapter}")
    console.print(f"[bold]Audiobook run:[/bold] {ctx.run_id}")

    plan = ctx.load_plan()
    if plan is None:
        if run_id:
            raise RuntimeError(f"No plan.json found for run '{run_id}' - it doesn't exist yet.")

        try:
            book = find_book(book_query)
            console.print(f"Fetching text for {book.title} by {book.author}...")
            text_path = ensure_book_text_downloaded(book)
            body = chunker.strip_gutenberg_boilerplate(text_path.read_text(encoding="utf-8"))
            chapters = chunker.split_into_chapters(body)
        except Exception as e:
            console.print(f"[red]Could not prepare book text: {e}[/red]")
            return ctx

        matching = [c for c in chapters if c.index == chapter]
        if not matching:
            available = ", ".join(str(c.index) for c in chapters) or "(none detected)"
            console.print(
                f"[red]Chapter {chapter} not found - {len(chapters)} chapters detected: {available}. "
                f"Run with --list-chapters to see what's available.[/red]"
            )
            return ctx
        selected = matching[0]

        raw_chunks = chunker.chunk_chapter_text(
            selected.body, settings.audiobook_chunk_target_words, settings.audiobook_chunk_max_words
        )
        if max_chunks is not None:
            raw_chunks = raw_chunks[:max_chunks]
        if not raw_chunks:
            console.print(f"[red]Chapter {chapter} of {book.title} produced no narratable text.[/red]")
            return ctx

        plan = AudiobookPlan(
            gutenberg_id=book.gutenberg_id,
            title=book.title,
            author=book.author,
            chapter_index=selected.index,
            chapter_title=selected.title,
            voice=voice or settings.gemini_tts_voice,
            chunks=[BookChunk(index=i, text=rc.text, word_count=rc.word_count) for i, rc in enumerate(raw_chunks)],
        )
        ctx.save_plan(plan)
        console.print(f"{selected.title}: {len(raw_chunks)} chunks, {plan.total_word_count} words.")
    else:
        if voice and voice != plan.voice:
            console.print(
                f"[yellow]--voice {voice} differs from this run's saved '{plan.voice}'; ignored on resume "
                f"(start a new run to change it).[/yellow]"
            )
        if chapter != plan.chapter_index:
            console.print(
                f"[yellow]--chapter {chapter} differs from this run's saved chapter {plan.chapter_index}; "
                f"ignored on resume.[/yellow]"
            )

    if force_cover or plan.cover_card.status != "done" or not ctx.cover_path.exists():
        console.print("Rendering cover card...")
        try:
            book = find_book(str(plan.gutenberg_id))
            illustration_path = ensure_illustration_downloaded(book)
            illustration_bytes = illustration_path.read_bytes() if illustration_path else None
            ctx.cover_path.write_bytes(compose_cover_card(plan, illustration_bytes))
            plan.cover_card.status = "done"
        except Exception as e:
            plan.cover_card.status = "failed"
            plan.cover_card.detail = str(e)
            console.print(f"[red]Cover card render failed: {e}[/red]")
        ctx.save_plan(plan)

    failed = run_chunk_tts_stage(plan, ctx, force=force_audio)
    if failed:
        console.print(
            f"[red]{len(failed)} chunk(s) failed narration. Fix the issue, then re-run with "
            f"--run-id {ctx.run_id}.[/red]"
        )
        return ctx

    failed = run_chunk_clip_stage(plan, ctx, force=force_clips)
    if failed:
        console.print(
            f"[red]{len(failed)} chunk(s) failed to render. Fix the issue, then re-run with "
            f"--run-id {ctx.run_id}.[/red]"
        )
        return ctx

    resolve_timeline(plan)
    ctx.save_plan(plan)

    if force_assembly or plan.assembly.status != "done" or not ctx.final_video_path.exists():
        console.print("Assembling final video...")
        try:
            concat_clips(plan, ctx)
            plan.assembly.status = "done"
            plan.final_video_path = str(ctx.final_video_path)
            console.print(f"[bold green]Audiobook video ready:[/bold green] {ctx.final_video_path}")
        except Exception as e:
            plan.assembly.status = "failed"
            plan.assembly.detail = str(e)
            console.print(f"[red]Final assembly failed: {e}[/red]")
        ctx.save_plan(plan)

    if privacy_status and plan.assembly.status == "done":
        if plan.upload.status == "done":
            console.print(f"[dim]Already uploaded: {plan.youtube_url}[/dim]")
        else:
            try:
                result = upload_video_raw(
                    build_audiobook_title(plan),
                    build_audiobook_description(plan),
                    build_audiobook_tags(plan),
                    ctx.final_video_path,
                    privacy_status,
                )
                plan.upload.status = "done"
                plan.youtube_video_id = result["video_id"]
                plan.youtube_url = result["url"]
                console.print(f"[bold green]Uploaded:[/bold green] {plan.youtube_url}")
            except Exception as e:
                plan.upload.status = "failed"
                plan.upload.detail = str(e)
                console.print(f"[red]YouTube upload failed: {e}[/red]")
            ctx.save_plan(plan)

    return ctx
