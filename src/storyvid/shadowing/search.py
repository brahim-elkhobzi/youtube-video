from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from rich.console import Console

from storyvid.models import WordTiming
from storyvid.settings import settings
from storyvid.shadowing.film_library import PD_FILMS
from storyvid.shadowing.models import PublicDomainFilm, QuoteMatch
from storyvid.shadowing.source_cache import ensure_film_downloaded, ensure_film_transcribed, load_transcript

console = Console()

# SequenceMatcher ratio threshold for treating a transcript window as a match. Whisper
# transcribes noisy archival dialogue (not clean single-speaker TTS), so exact substring
# matching is too brittle - this tolerates a misheard word or minor punctuation/contraction
# drift ("I hate you" vs "I hate ya") without needing a separate user-supplied variants list.
MATCH_THRESHOLD = 0.72


def _normalize(word: str) -> str:
    return re.sub(r"[^a-z']", "", word.lower().strip())


@dataclass
class _Window:
    start_idx: int
    end_idx: int  # inclusive
    score: float


def _find_windows(phrase_words: list[str], transcript: list[WordTiming]) -> list[_Window]:
    n = len(phrase_words)
    if n == 0 or len(transcript) < n:
        return []
    norm_transcript = [_normalize(w.word) for w in transcript]
    norm_phrase = " ".join(_normalize(w) for w in phrase_words)

    windows: list[_Window] = []
    for i in range(len(norm_transcript) - n + 1):
        window_text = " ".join(norm_transcript[i : i + n])
        score = SequenceMatcher(None, norm_phrase, window_text).ratio()
        if score >= MATCH_THRESHOLD:
            windows.append(_Window(start_idx=i, end_idx=i + n - 1, score=score))
    return windows


def _collapse_overlapping(windows: list[_Window]) -> list[_Window]:
    """Non-max suppression: a real occurrence produces several adjacent high-scoring windows
    (one per nearby start offset) - keep only the best-scoring window per overlapping cluster,
    otherwise one real hit looks like several independent matches."""
    kept: list[_Window] = []
    for w in sorted(windows, key=lambda w: -w.score):
        if any(w.start_idx <= k.end_idx and w.end_idx >= k.start_idx for k in kept):
            continue
        kept.append(w)
    return kept


def _match_in_film(phrase: str, film: PublicDomainFilm) -> QuoteMatch | None:
    video_path = ensure_film_downloaded(film)
    ensure_film_transcribed(film, video_path)
    transcript = load_transcript(film)

    phrase_words = phrase.split()
    windows = _collapse_overlapping(_find_windows(phrase_words, transcript))
    if not windows:
        return None

    best = max(windows, key=lambda w: w.score)
    matched_words = transcript[best.start_idx : best.end_idx + 1]
    clip_start = max(0.0, matched_words[0].start - settings.shadowing_clip_pad_before_sec)
    clip_end = matched_words[-1].end + settings.shadowing_clip_pad_after_sec

    # Caption every word actually spoken within the padded clip span, not just the searched
    # phrase itself - otherwise anything said during the ~1s lead-in/lead-out padding shows up
    # on screen with no subtitle at all, even though it's audible.
    spoken_in_clip = [w for w in transcript if clip_start <= w.start < clip_end]

    return QuoteMatch(
        film_archive_id=film.archive_id,
        film_title=film.title,
        film_year=film.year,
        quote_text=" ".join(w.word for w in matched_words),
        confidence=best.score,
        start_sec=clip_start,
        end_sec=clip_end,
        word_timings=[
            WordTiming(word=w.word, start=w.start - clip_start, end=w.end - clip_start) for w in spoken_in_clip
        ],
    )


def find_quote_matches(
    phrase: str,
    films: list[PublicDomainFilm] | None = None,
    num_needed: int = 3,
    exclude_films: tuple[str, ...] = (),
) -> list[QuoteMatch]:
    """Search the (cached, transcribed) film library for up to `num_needed` distinct-film
    matches of `phrase`. Returns fewer than `num_needed` - possibly zero - if the library
    doesn't contain enough matches; that's a normal outcome here, not an error, given how
    small the public-domain sound-film catalog is.
    """
    films = films if films is not None else PD_FILMS
    matches: list[QuoteMatch] = []
    for film in films:
        if len(matches) >= num_needed:
            break
        if film.archive_id in exclude_films:
            continue
        try:
            match = _match_in_film(phrase, film)
        except Exception as e:
            # A single film that's gone dark on archive.org, failed to download, or hit any
            # other error must not take down the whole search - skip it and keep going, the
            # same way clip rendering skips/marks-failed per item instead of crashing the run.
            console.print(f"[yellow]Skipping {film.title} ({film.year}): {e}[/yellow]")
            continue
        if match is not None:
            matches.append(match)
    return matches
