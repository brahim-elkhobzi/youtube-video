from __future__ import annotations

from dataclasses import dataclass

from storyvid.models import WordTiming
from storyvid.settings import settings
from storyvid.shadowing.language import is_english
from storyvid.shadowing.models import PublicDomainFilm, QuoteMatch
from storyvid.shadowing.source_cache import ensure_film_downloaded, ensure_film_transcribed, load_transcript
from storyvid.subtitles.chunker import SENTENCE_END_CHARS
from storyvid.video.ffmpeg_utils import ffprobe_duration_sec

# Safety valve only, not a normal target line length: a genuine sentence-ending punctuation
# mark should end almost every group well under this. This only fires when Whisper's
# punctuation prediction fails entirely across a long stretch of noisy archival audio, so a
# single "phrase" clip still can't balloon to an unreasonable length.
_MAX_SENTENCE_WORDS_FALLBACK = 25


@dataclass
class _SceneWindow:
    start_sec: float
    end_sec: float
    word_count: int


def _group_into_sentences(words: list[WordTiming]) -> list[list[WordTiming]]:
    """Group words into complete sentence/clause units, breaking on real sentence-ending
    punctuation rather than an arbitrary word count. Unlike
    subtitles/chunker.py:group_word_timings() (built for wrapping ON-SCREEN CAPTION LINES to a
    readable ~8-word width in clipper.py), this decides what a "phrase" for shadowing practice
    actually IS - cutting mid-sentence here doesn't just make one caption line slightly long, it
    produces a separate, meaningless fragment delivered as its own teachable phrase. No forced
    minimum length either: a short complete sentence ("Really?") is a legitimate phrase on its
    own, not something that needs merging with a neighbor for padding.
    """
    groups: list[list[WordTiming]] = []
    current: list[WordTiming] = []
    for w in words:
        current.append(w)
        ends_sentence = w.word.rstrip("'\"").endswith(SENTENCE_END_CHARS)
        if ends_sentence or len(current) >= _MAX_SENTENCE_WORDS_FALLBACK:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return groups


def _find_best_window(transcript: list[WordTiming], film_duration: float, window_sec: float, edge_buffer_sec: float) -> _SceneWindow:
    """Slide a window across the transcript and keep the one with the most words in it, as a
    proxy for "dense back-and-forth dialogue" rather than a quiet/action-only stretch. Skips
    `edge_buffer_sec` at the start and end, since that's usually opening/closing credits with
    little or no dialogue.
    """
    if not transcript:
        raise RuntimeError("Transcript is empty - cannot select a scene window")

    lo, hi = edge_buffer_sec, max(edge_buffer_sec, film_duration - edge_buffer_sec - window_sec)
    if hi <= lo:
        # Film too short for the requested buffer/window - fall back to spanning the whole film.
        lo, hi = 0.0, max(0.0, film_duration - window_sec)

    step = 30.0
    best: _SceneWindow | None = None
    t = lo
    while t <= hi:
        word_count = sum(1 for w in transcript if t <= w.start < t + window_sec)
        if best is None or word_count > best.word_count:
            best = _SceneWindow(start_sec=t, end_sec=t + window_sec, word_count=word_count)
        t += step

    assert best is not None
    return best


def _group_into_phrases(transcript: list[WordTiming], window: _SceneWindow) -> list[list[WordTiming]]:
    """Group the words inside `window` into complete-sentence phrase units (see
    _group_into_sentences), dropping any that aren't English - some PD films mix in other
    languages (e.g. Spanish-language scenes), which isn't useful content for an English lesson."""
    words_in_window = [w for w in transcript if window.start_sec <= w.start < window.end_sec]
    groups = _group_into_sentences(words_in_window)
    return [g for g in groups if is_english(" ".join(w.word for w in g))]


def select_scene_phrases(
    film: PublicDomainFilm, window_sec: float | None = None, edge_buffer_sec: float | None = None
) -> list[QuoteMatch]:
    """Pick a dialogue-dense window from `film` (not just the raw first N minutes, which is
    usually opening credits) and split it into short phrase-level QuoteMatch entries, shaped the
    same as search.py's cross-film matches so clipper.render_quote_clip can render either.
    """
    window_sec = window_sec if window_sec is not None else settings.shadow_scene_window_sec
    edge_buffer_sec = edge_buffer_sec if edge_buffer_sec is not None else settings.shadow_scene_edge_buffer_sec

    video_path = ensure_film_downloaded(film)
    ensure_film_transcribed(film, video_path)
    transcript = load_transcript(film)
    film_duration = ffprobe_duration_sec(video_path)

    window = _find_best_window(transcript, film_duration, window_sec, edge_buffer_sec)
    phrase_groups = _group_into_phrases(transcript, window)

    # Consecutive groups here are directly adjacent in the source dialogue (they partition one
    # continuous window), so a fixed +/-1s pad on both sides routinely eats into the neighboring
    # phrase's own words - the tail of clip N then replays as the head of clip N+1, showing the
    # same footage/dialogue twice in a row. Precompute a single shared cut point at the midpoint
    # of each inter-phrase silence gap, so both sides split that gap instead of each
    # independently claiming the whole thing (which still overlapped, just one boundary short of
    # the neighbor's own words instead of zero).
    gap_midpoints = [
        (phrase_groups[i][-1].end + phrase_groups[i + 1][0].start) / 2 for i in range(len(phrase_groups) - 1)
    ]

    matches: list[QuoteMatch] = []
    for idx, group in enumerate(phrase_groups):
        if not group:
            continue

        clip_start = max(0.0, group[0].start - settings.shadowing_clip_pad_before_sec)
        if idx > 0:
            clip_start = max(clip_start, gap_midpoints[idx - 1])
        clip_start = min(clip_start, group[0].start)  # never cut into this phrase's own first word

        clip_end = group[-1].end + settings.shadowing_clip_pad_after_sec
        if idx + 1 < len(phrase_groups):
            clip_end = min(clip_end, gap_midpoints[idx])
        clip_end = max(clip_end, group[-1].end)  # never cut into this phrase's own last word

        # Caption every word actually spoken within the (now neighbor-bounded) clip span, not
        # just this phrase's own group - covers any silence-gap padding that still made it in.
        spoken_in_clip = [w for w in transcript if clip_start <= w.start < clip_end]

        matches.append(
            QuoteMatch(
                film_archive_id=film.archive_id,
                film_title=film.title,
                film_year=film.year,
                quote_text=" ".join(w.word for w in group),
                confidence=1.0,  # direct segmentation of the chosen window, not a fuzzy search hit
                start_sec=clip_start,
                end_sec=clip_end,
                word_timings=[
                    WordTiming(word=w.word, start=w.start - clip_start, end=w.end - clip_start)
                    for w in spoken_in_clip
                ],
            )
        )
    return matches


def _quote_match_for_group(film: PublicDomainFilm, transcript: list[WordTiming], group: list[WordTiming]) -> QuoteMatch:
    clip_start = max(0.0, group[0].start - settings.shadowing_clip_pad_before_sec)
    clip_end = group[-1].end + settings.shadowing_clip_pad_after_sec
    spoken_in_clip = [w for w in transcript if clip_start <= w.start < clip_end]
    return QuoteMatch(
        film_archive_id=film.archive_id,
        film_title=film.title,
        film_year=film.year,
        quote_text=" ".join(w.word for w in group),
        confidence=1.0,
        start_sec=clip_start,
        end_sec=clip_end,
        word_timings=[WordTiming(word=w.word, start=w.start - clip_start, end=w.end - clip_start) for w in spoken_in_clip],
    )


def select_spread_phrases(
    film: PublicDomainFilm, count: int = 5, edge_buffer_sec: float | None = None
) -> list[QuoteMatch]:
    """Pick `count` phrase lines spread across the *whole* film (not confined to one window,
    unlike select_scene_phrases above) - for shadowing/repeat_pipeline.py's "N phrases, each
    repeated several times" format.

    Selection heuristic: chunk the whole usable transcript into complete-sentence phrase units
    (see _group_into_sentences), then divide the usable timeline into `count` equal segments and
    take the longest (most substantial - a better proxy for "a real line" than a one-word
    interjection) candidate phrase from each segment, so picks are spread across the film rather
    than clustered together.
    """
    edge_buffer_sec = edge_buffer_sec if edge_buffer_sec is not None else settings.shadow_scene_edge_buffer_sec

    video_path = ensure_film_downloaded(film)
    ensure_film_transcribed(film, video_path)
    transcript = load_transcript(film)
    film_duration = ffprobe_duration_sec(video_path)

    lo, hi = edge_buffer_sec, max(edge_buffer_sec, film_duration - edge_buffer_sec)
    if hi <= lo:
        lo, hi = 0.0, film_duration

    usable_words = [w for w in transcript if lo <= w.start < hi]
    groups = [
        g
        for g in _group_into_sentences(usable_words)
        if len(g) >= 3 and is_english(" ".join(w.word for w in g))  # skip fragments and non-English lines
    ]
    if not groups:
        return []

    segment_len = (hi - lo) / count
    matches: list[QuoteMatch] = []
    for i in range(count):
        seg_start = lo + i * segment_len
        seg_end = seg_start + segment_len
        seg_candidates = [g for g in groups if seg_start <= g[0].start < seg_end]
        if not seg_candidates:
            continue
        best_group = max(seg_candidates, key=len)
        matches.append(_quote_match_for_group(film, transcript, best_group))

    return matches
