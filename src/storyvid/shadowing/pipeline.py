from __future__ import annotations

from rich.console import Console

from storyvid.settings import settings
from storyvid.shadowing import clipper, intro_outro, titlecard
from storyvid.shadowing.film_library import PD_FILMS
from storyvid.shadowing.models import ClipPlanItem, PhraseSegment, PublicDomainFilm, ShadowingPlan
from storyvid.shadowing.phrase_bank import pick_phrases
from storyvid.shadowing.run_context import ShadowingContext
from storyvid.shadowing.search import find_quote_matches
from storyvid.video.ffmpeg_utils import run_ffmpeg

console = Console()


def _film_by_id(archive_id: str) -> PublicDomainFilm:
    for film in PD_FILMS:
        if film.archive_id == archive_id:
            return film
    raise RuntimeError(f"Film '{archive_id}' not found in the current film library")


def _build_segments(
    phrases: list[str] | None, seed: str, num_phrases: int, clips_per_phrase: int
) -> list[PhraseSegment]:
    """Search only happens here, on first plan creation - a resumed run reuses the saved plan's
    segments rather than re-searching (mirrors run_reel's "translate/search once" pattern).
    Explicit phrases are never silently swapped out, even on a zero-match result, so the caller
    can see exactly what didn't work; only auto-picked phrases get replaced when they underperform.
    """
    segments: list[PhraseSegment] = []
    explicit = list(phrases or [])
    if len(explicit) > num_phrases:
        console.print(f"[yellow]{len(explicit)} phrases given but only {num_phrases} requested; extra ignored.[/yellow]")
        explicit = explicit[:num_phrases]

    for phrase in explicit:
        matches = find_quote_matches(phrase, PD_FILMS, clips_per_phrase)
        segments.append(PhraseSegment(phrase=phrase, items=[ClipPlanItem(match=m) for m in matches]))
        if len(matches) < clips_per_phrase:
            console.print(
                f"[yellow]Phrase '{phrase}': found {len(matches)}/{clips_per_phrase} distinct-film matches.[/yellow]"
            )

    remaining_slots = num_phrases - len(segments)
    tried: set[str] = set(explicit)
    max_attempts = max(remaining_slots * 4, 1)  # bounded - don't loop forever if the bank/library is thin
    attempts = 0
    while remaining_slots > 0 and attempts < max_attempts:
        attempts += 1
        candidates = pick_phrases(seed=f"{seed}-{attempts}", count=remaining_slots, exclude=tried)
        if not candidates:
            break
        for phrase in candidates:
            if remaining_slots <= 0:
                break
            tried.add(phrase)
            matches = find_quote_matches(phrase, PD_FILMS, clips_per_phrase)
            if len(matches) < settings.shadowing_min_matches_per_phrase:
                console.print(f"[dim]Auto-picked phrase '{phrase}' only found {len(matches)} match(es), trying another.[/dim]")
                continue
            segments.append(PhraseSegment(phrase=phrase, items=[ClipPlanItem(match=m) for m in matches]))
            remaining_slots -= 1

    return segments


def _usable_indices(plan: ShadowingPlan) -> set[int]:
    return {
        i for i, s in enumerate(plan.segments) if len(s.items) >= settings.shadowing_min_matches_per_phrase
    }


def run_shadowing(
    phrases: list[str] | None = None,
    seed: str = "",
    num_phrases: int | None = None,
    clips_per_phrase: int | None = None,
    run_id: str | None = None,
    force_render: bool = False,
    force_titlecard: bool = False,
) -> ShadowingContext:
    num_phrases = num_phrases if num_phrases is not None else settings.shadowing_num_phrases
    clips_per_phrase = clips_per_phrase if clips_per_phrase is not None else settings.shadowing_clips_per_phrase

    ctx = ShadowingContext(run_id) if run_id else ShadowingContext.create(seed or (phrases[0] if phrases else ""))
    console.print(f"[bold]Shadowing run:[/bold] {ctx.run_id}")

    plan = ctx.load_plan()
    if plan is None:
        if run_id:
            raise RuntimeError(f"No plan.json found for run '{run_id}' - it doesn't exist yet.")
        console.print("Searching the public-domain film library for phrase matches...")
        segments = _build_segments(phrases, seed, num_phrases, clips_per_phrase)
        plan = ShadowingPlan(
            seed=seed, requested_num_phrases=num_phrases, clips_per_phrase=clips_per_phrase, segments=segments
        )
        ctx.save_plan(plan)
    elif clips_per_phrase != plan.clips_per_phrase:
        console.print(
            f"[yellow]--clips-per-phrase={clips_per_phrase} differs from this run's saved "
            f"{plan.clips_per_phrase}; ignored on resume (start a new run to change it).[/yellow]"
        )

    usable = _usable_indices(plan)
    if len(usable) < settings.shadowing_min_phrases:
        console.print(
            f"[red]Only {len(usable)}/{settings.shadowing_min_phrases} phrases have enough matches "
            f"({settings.shadowing_min_matches_per_phrase}+ clips each). Not enough to assemble a video - "
            f"try different --phrase values, a different --seed, or grow the film library.[/red]"
        )
        return ctx

    for seg_idx, segment in enumerate(plan.segments):
        if seg_idx not in usable:
            continue

        if force_titlecard or segment.intro_status != "done" or not ctx.phrase_intro_path(seg_idx).exists():
            console.print(f"Phrase {seg_idx + 1}/{len(plan.segments)} ('{segment.phrase}'): rendering phrase card...")
            try:
                titlecard.render_card_video(
                    titlecard.compose_phrase_card(segment.phrase, seg_idx + 1, len(plan.segments)),
                    ctx.phrase_intro_path(seg_idx),
                )
                segment.intro_path = str(ctx.phrase_intro_path(seg_idx))
                segment.intro_status = "done"
            except Exception as e:
                console.print(f"[red]Phrase {seg_idx + 1} intro card failed: {e}[/red]")
                segment.intro_status = "failed"
            ctx.save_plan(plan)

        for clip_idx, item in enumerate(segment.items):
            film = _film_by_id(item.match.film_archive_id)

            movie_card_path = ctx.movie_card_path(seg_idx, clip_idx)
            if force_titlecard or item.titlecard_status != "done" or not movie_card_path.exists():
                console.print(
                    f"Phrase {seg_idx + 1}, clip {clip_idx + 1}/{len(segment.items)}: rendering movie card "
                    f"({film.title}, {film.year})..."
                )
                try:
                    titlecard.render_card_video(titlecard.compose_movie_card(film), movie_card_path)
                    item.titlecard_path = str(movie_card_path)
                    item.titlecard_status = "done"
                except Exception as e:
                    console.print(f"[red]Movie card failed: {e}[/red]")
                    item.titlecard_status = "failed"
                ctx.save_plan(plan)

            clip_path = ctx.clip_path(seg_idx, clip_idx)
            if force_render or item.render_status != "done" or not clip_path.exists():
                console.print(
                    f"Phrase {seg_idx + 1}, clip {clip_idx + 1}/{len(segment.items)}: rendering clip from "
                    f"{film.title} ({film.year})..."
                )
                try:
                    clipper.render_quote_clip(film, item.match, ctx.clip_ass_path(seg_idx, clip_idx), clip_path)
                    item.clip_path = str(clip_path)
                    item.render_status = "done"
                except Exception as e:
                    console.print(f"[red]Clip render failed: {e}[/red]")
                    item.render_status = "failed"
                ctx.save_plan(plan)

    if plan.intro.status != "done" or not ctx.intro_path.exists():
        console.print("Rendering intro card...")
        try:
            intro_outro.render_intro(ctx.intro_path, len(plan.segments), plan.clips_per_phrase)
            plan.intro.status = "done"
        except Exception as e:
            plan.intro.status = "failed"
            plan.intro.detail = str(e)
            console.print(f"[red]Intro render failed: {e}[/red]")
        ctx.save_plan(plan)

    if plan.outro.status != "done" or not ctx.outro_path.exists():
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
    if plan.outro.status != "done":
        not_ready.append("outro")
    for seg_idx, segment in enumerate(plan.segments):
        if seg_idx not in usable:
            continue
        if segment.intro_status != "done":
            not_ready.append(f"phrase {seg_idx + 1} intro")
        for clip_idx, item in enumerate(segment.items):
            if item.render_status != "done" or item.titlecard_status != "done":
                not_ready.append(f"phrase {seg_idx + 1} clip {clip_idx + 1}")

    if not_ready:
        console.print(f"[red]Cannot assemble yet - not finished: {', '.join(not_ready)}[/red]")
        return ctx

    console.print("Assembling final video...")
    filelist_lines = [f"file '{ctx.intro_path.resolve().as_posix()}'"]
    for seg_idx, segment in enumerate(plan.segments):
        if seg_idx not in usable:
            continue
        filelist_lines.append(f"file '{ctx.phrase_intro_path(seg_idx).resolve().as_posix()}'")
        for clip_idx in range(len(segment.items)):
            filelist_lines.append(f"file '{ctx.movie_card_path(seg_idx, clip_idx).resolve().as_posix()}'")
            filelist_lines.append(f"file '{ctx.clip_path(seg_idx, clip_idx).resolve().as_posix()}'")
    filelist_lines.append(f"file '{ctx.outro_path.resolve().as_posix()}'")
    ctx.filelist_path.write_text("\n".join(filelist_lines), encoding="utf-8")

    try:
        run_ffmpeg(
            ["-f", "concat", "-safe", "0", "-i", str(ctx.filelist_path), "-c", "copy", str(ctx.final_video_path)],
            description="final shadowing concat",
        )
        plan.assembly.status = "done"
        plan.final_video_path = str(ctx.final_video_path)
        console.print(f"[bold green]Shadowing video ready:[/bold green] {ctx.final_video_path}")
    except Exception as e:
        plan.assembly.status = "failed"
        plan.assembly.detail = str(e)
        console.print(f"[red]Final assembly failed: {e}[/red]")
    ctx.save_plan(plan)

    return ctx
