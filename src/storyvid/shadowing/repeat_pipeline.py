from __future__ import annotations

from rich.console import Console

from storyvid.settings import settings
from storyvid.shadowing import clipper, intro_outro, titlecard
from storyvid.shadowing.film_library import find_film
from storyvid.shadowing.models import RepeatClip, RepeatPhraseItem, RepeatPlan
from storyvid.shadowing.repeat_context import RepeatContext
from storyvid.shadowing.scene_selector import select_spread_phrases
from storyvid.video.ffmpeg_utils import run_ffmpeg

console = Console()


def run_shadow_repeat(
    film_query: str,
    run_id: str | None = None,
    num_phrases: int | None = None,
    speeds: list[float] | None = None,
    force_render: bool = False,
    force_titlecard: bool = False,
) -> RepeatContext:
    num_phrases = num_phrases if num_phrases is not None else settings.shadow_repeat_num_phrases
    speeds = speeds if speeds else settings.shadow_repeat_speeds

    ctx = RepeatContext(run_id) if run_id else RepeatContext.create(film_query)
    console.print(f"[bold]Shadow-repeat run:[/bold] {ctx.run_id}")

    plan = ctx.load_plan()
    if plan is None:
        if run_id:
            raise RuntimeError(f"No plan.json found for run '{run_id}' - it doesn't exist yet.")

        film = find_film(film_query)
        console.print(f"Picking {num_phrases} phrases spread across {film.title} ({film.year})...")
        try:
            matches = select_spread_phrases(film, count=num_phrases)
        except Exception as e:
            # Tied to the one film the caller asked for - no fallback to try another, but must
            # still fail cleanly instead of crashing with a raw traceback (see shadow-scene's
            # identical fix for the same reason: source_cache/network errors are common enough
            # here - archive.org items can go dark, downloads can fail - to always expect them).
            console.print(f"[red]Could not prepare '{film.title}': {e}[/red]")
            console.print("[red]Try a different film from the library, or check the film's archive.org page directly.[/red]")
            return ctx
        if not matches:
            console.print(f"[red]No usable phrases found for {film.title} - try a different film.[/red]")
            return ctx

        plan = RepeatPlan(
            film_archive_id=film.archive_id,
            film_title=film.title,
            film_year=film.year,
            speeds=list(speeds),
            phrases=[RepeatPhraseItem(match=m, repeats=[RepeatClip(speed=s) for s in speeds]) for m in matches],
        )
        ctx.save_plan(plan)
        console.print(f"Found {len(matches)} phrases.")
    elif list(speeds) != plan.speeds:
        console.print(
            f"[yellow]--speed {speeds} differs from this run's saved {plan.speeds}; ignored on resume "
            f"(start a new run to change it).[/yellow]"
        )

    film = find_film(plan.film_archive_id)

    if force_titlecard or plan.intro.status != "done" or not ctx.intro_path.exists():
        console.print("Rendering intro card...")
        try:
            intro_outro.render_repeat_intro(ctx.intro_path, film, len(plan.phrases), plan.speeds)
            plan.intro.status = "done"
        except Exception as e:
            plan.intro.status = "failed"
            plan.intro.detail = str(e)
            console.print(f"[red]Intro render failed: {e}[/red]")
        ctx.save_plan(plan)

    if force_titlecard or plan.movie_card.status != "done" or not ctx.movie_card_path.exists():
        console.print(f"Rendering movie card ({film.title}, {film.year})...")
        try:
            titlecard.render_card_video(titlecard.compose_movie_card(film), ctx.movie_card_path)
            plan.movie_card.status = "done"
        except Exception as e:
            plan.movie_card.status = "failed"
            plan.movie_card.detail = str(e)
            console.print(f"[red]Movie card render failed: {e}[/red]")
        ctx.save_plan(plan)

    for phrase_idx, item in enumerate(plan.phrases):
        for repeat_idx, repeat in enumerate(item.repeats):
            clip_path = ctx.repeat_clip_path(phrase_idx, repeat_idx)
            if force_render or repeat.status != "done" or not clip_path.exists():
                console.print(
                    f"Phrase {phrase_idx + 1}/{len(plan.phrases)}, repeat {repeat_idx + 1}/{len(item.repeats)} "
                    f"({repeat.speed:.2f}x): rendering..."
                )
                try:
                    clipper.render_quote_clip(
                        film, item.match, ctx.repeat_ass_path(phrase_idx, repeat_idx), clip_path, speed=repeat.speed
                    )
                    repeat.clip_path = str(clip_path)
                    repeat.status = "done"
                except Exception as e:
                    console.print(f"[red]Phrase {phrase_idx + 1} repeat {repeat_idx + 1} failed: {e}[/red]")
                    repeat.status = "failed"
                ctx.save_plan(plan)

    if force_titlecard or plan.outro.status != "done" or not ctx.outro_path.exists():
        console.print("Rendering outro card...")
        try:
            intro_outro.render_outro(ctx.outro_path)
            plan.outro.status = "done"
        except Exception as e:
            plan.outro.status = "failed"
            plan.outro.detail = str(e)
            console.print(f"[red]Outro render failed: {e}[/red]")
        ctx.save_plan(plan)

    not_ready: list[str] = []
    if plan.intro.status != "done":
        not_ready.append("intro")
    if plan.movie_card.status != "done":
        not_ready.append("movie card")
    if plan.outro.status != "done":
        not_ready.append("outro")
    for phrase_idx, item in enumerate(plan.phrases):
        for repeat_idx, repeat in enumerate(item.repeats):
            if repeat.status != "done":
                not_ready.append(f"phrase {phrase_idx + 1} repeat {repeat_idx + 1}")

    if not_ready:
        console.print(f"[red]Cannot assemble yet - not finished: {', '.join(not_ready)}[/red]")
        return ctx

    console.print("Assembling final video...")
    filelist_lines = [
        f"file '{ctx.intro_path.resolve().as_posix()}'",
        f"file '{ctx.movie_card_path.resolve().as_posix()}'",
    ]
    for phrase_idx, item in enumerate(plan.phrases):
        for repeat_idx in range(len(item.repeats)):
            filelist_lines.append(f"file '{ctx.repeat_clip_path(phrase_idx, repeat_idx).resolve().as_posix()}'")
    filelist_lines.append(f"file '{ctx.outro_path.resolve().as_posix()}'")
    ctx.filelist_path.write_text("\n".join(filelist_lines), encoding="utf-8")

    try:
        run_ffmpeg(
            ["-f", "concat", "-safe", "0", "-i", str(ctx.filelist_path), "-c", "copy", str(ctx.final_video_path)],
            description="final shadow-repeat concat",
        )
        plan.assembly.status = "done"
        plan.final_video_path = str(ctx.final_video_path)
        console.print(f"[bold green]Shadow-repeat video ready:[/bold green] {ctx.final_video_path}")
    except Exception as e:
        plan.assembly.status = "failed"
        plan.assembly.detail = str(e)
        console.print(f"[red]Final assembly failed: {e}[/red]")
    ctx.save_plan(plan)

    return ctx
