from __future__ import annotations

from rich.console import Console

from storyvid.settings import settings
from storyvid.shadowing import clipper, intro_outro, titlecard
from storyvid.shadowing.film_library import find_film
from storyvid.shadowing.models import ScenePhraseItem, ScenePlan
from storyvid.shadowing.scene_context import SceneContext
from storyvid.shadowing.scene_selector import select_scene_phrases
from storyvid.video.ffmpeg_utils import run_ffmpeg

console = Console()


def run_shadow_scene(
    film_query: str,
    run_id: str | None = None,
    window_sec: float | None = None,
    speed: float | None = None,
    force_render: bool = False,
    force_titlecard: bool = False,
) -> SceneContext:
    speed = speed if speed is not None else settings.shadow_scene_speed
    window_sec = window_sec if window_sec is not None else settings.shadow_scene_window_sec

    ctx = SceneContext(run_id) if run_id else SceneContext.create(film_query)
    console.print(f"[bold]Shadow-scene run:[/bold] {ctx.run_id}")

    plan = ctx.load_plan()
    if plan is None:
        if run_id:
            raise RuntimeError(f"No plan.json found for run '{run_id}' - it doesn't exist yet.")

        film = find_film(film_query)
        console.print(
            f"Selecting a dialogue-dense {window_sec / 60:.1f}-minute window from {film.title} ({film.year})..."
        )
        try:
            matches = select_scene_phrases(film, window_sec=window_sec)
        except Exception as e:
            # Unlike shadow's find_quote_matches (which can just skip a bad film and try
            # another), shadow-scene is tied to the one film the caller asked for - there's no
            # fallback to fall through to, but it must still fail cleanly instead of crashing
            # with a raw traceback and leaving an empty, plan-less run directory behind.
            console.print(f"[red]Could not prepare '{film.title}': {e}[/red]")
            console.print("[red]Try a different film from the library, or check the film's archive.org page directly.[/red]")
            return ctx
        if len(matches) > settings.shadow_scene_max_phrases:
            console.print(
                f"[yellow]{len(matches)} phrases found in this window - capping at "
                f"{settings.shadow_scene_max_phrases} to keep the video a reasonable length.[/yellow]"
            )
            matches = matches[: settings.shadow_scene_max_phrases]
        if not matches:
            console.print(f"[red]No dialogue phrases found for {film.title} - try a different film.[/red]")
            return ctx

        plan = ScenePlan(
            film_archive_id=film.archive_id,
            film_title=film.title,
            film_year=film.year,
            window_start_sec=matches[0].start_sec,
            window_end_sec=matches[-1].end_sec,
            speed=speed,
            phrases=[ScenePhraseItem(match=m) for m in matches],
        )
        ctx.save_plan(plan)
        console.print(f"Found {len(matches)} phrases in the selected window.")

    film = find_film(plan.film_archive_id)

    if force_titlecard or plan.intro.status != "done" or not ctx.intro_path.exists():
        console.print("Rendering intro card...")
        try:
            intro_outro.render_scene_intro(ctx.intro_path, film, len(plan.phrases), plan.speed)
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

    for idx, item in enumerate(plan.phrases):
        slow_path = ctx.phrase_clip_path(idx, "slow")
        if force_render or item.slow_render_status != "done" or not slow_path.exists():
            console.print(f"Phrase {idx + 1}/{len(plan.phrases)}: rendering slow ({plan.speed:.2f}x) clip...")
            try:
                clipper.render_quote_clip(
                    film, item.match, ctx.phrase_ass_path(idx, "slow"), slow_path, speed=plan.speed
                )
                item.slow_clip_path = str(slow_path)
                item.slow_render_status = "done"
            except Exception as e:
                console.print(f"[red]Phrase {idx + 1} slow clip failed: {e}[/red]")
                item.slow_render_status = "failed"
            ctx.save_plan(plan)

        normal_path = ctx.phrase_clip_path(idx, "normal")
        if force_render or item.normal_render_status != "done" or not normal_path.exists():
            console.print(f"Phrase {idx + 1}/{len(plan.phrases)}: rendering normal-speed clip...")
            try:
                clipper.render_quote_clip(
                    film, item.match, ctx.phrase_ass_path(idx, "normal"), normal_path, speed=1.0
                )
                item.normal_clip_path = str(normal_path)
                item.normal_render_status = "done"
            except Exception as e:
                console.print(f"[red]Phrase {idx + 1} normal clip failed: {e}[/red]")
                item.normal_render_status = "failed"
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
    for idx, item in enumerate(plan.phrases):
        if item.slow_render_status != "done" or item.normal_render_status != "done":
            not_ready.append(f"phrase {idx + 1}")

    if not_ready:
        console.print(f"[red]Cannot assemble yet - not finished: {', '.join(not_ready)}[/red]")
        return ctx

    console.print("Assembling final video...")
    filelist_lines = [
        f"file '{ctx.intro_path.resolve().as_posix()}'",
        f"file '{ctx.movie_card_path.resolve().as_posix()}'",
    ]
    for idx in range(len(plan.phrases)):
        filelist_lines.append(f"file '{ctx.phrase_clip_path(idx, 'slow').resolve().as_posix()}'")
        filelist_lines.append(f"file '{ctx.phrase_clip_path(idx, 'normal').resolve().as_posix()}'")
    filelist_lines.append(f"file '{ctx.outro_path.resolve().as_posix()}'")
    ctx.filelist_path.write_text("\n".join(filelist_lines), encoding="utf-8")

    try:
        run_ffmpeg(
            ["-f", "concat", "-safe", "0", "-i", str(ctx.filelist_path), "-c", "copy", str(ctx.final_video_path)],
            description="final shadow-scene concat",
        )
        plan.assembly.status = "done"
        plan.final_video_path = str(ctx.final_video_path)
        console.print(f"[bold green]Shadow-scene video ready:[/bold green] {ctx.final_video_path}")
    except Exception as e:
        plan.assembly.status = "failed"
        plan.assembly.detail = str(e)
        console.print(f"[red]Final assembly failed: {e}[/red]")
    ctx.save_plan(plan)

    return ctx
