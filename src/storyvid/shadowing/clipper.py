from __future__ import annotations

from pathlib import Path

from storyvid.settings import settings
from storyvid.shadowing.models import PublicDomainFilm, QuoteMatch
from storyvid.shadowing.source_cache import ensure_film_downloaded
from storyvid.subtitles.ass_builder import build_shadowing_ass_content
from storyvid.subtitles.chunker import CaptionWord, group_word_timings
from storyvid.video.ffmpeg_utils import run_ffmpeg


def shared_encode_args() -> list[str]:
    """Args shared by every renderer in this package (clips, title cards, intro/outro) so they
    never drift from each other - required because the final assembly (pipeline.py) uses
    ffmpeg's stream-copy concat-demuxer (the same technique as video/assemble.py:concat_clips),
    which needs byte-for-byte matching codec/resolution/fps/audio-layout across every
    concatenated piece, not just matching video codec.
    """
    return [
        "-r",
        str(settings.shadowing_video_fps),
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "20",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
    ]


def _letterbox_filter() -> str:
    """Scale-to-fit + pad, not crop-to-fill. Archival PD film transfers are frequently 4:3;
    cropping to fill a 16:9 target risks cropping the speaker's face out of frame. Also
    normalizes fps here (not just via the output -r flag) since sources are often
    VFR/23.976/29.97fps and a filter-graph fps conversion is what actually drops/duplicates
    frames correctly. Video fills the whole frame (vertically centered) - captions are burned
    directly on top of the picture (see render_quote_clip), not into a separate bar.
    """
    w, h = settings.shadowing_video_width, settings.shadowing_video_height
    return (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,fps={settings.shadowing_video_fps}"
    )


def _escape_ffmpeg_filter_path(path: Path) -> str:
    p = str(path.resolve()).replace("\\", "/")
    return p.replace(":", "\\:")


def render_quote_clip(
    film: PublicDomainFilm, match: QuoteMatch, ass_path: Path, output_path: Path, speed: float = 1.0
) -> None:
    """Trim `match`'s segment out of `film`'s cached source, letterbox it to the shared target
    resolution, and burn in a single karaoke-highlighted caption line for the quote - all in one
    encode pass. This is a deliberate deviation from the main pipeline's two-pass "silent
    concat, then one whole-video caption burn-in" (video/assemble.py:burn_in_captions):
    shadowing captions are self-contained per clip (not a continuous absolute timeline across
    many scenes), so per-clip burn-in avoids re-encoding the entire final video a second time.

    `speed` < 1.0 slows the clip down (video via `setpts`, audio via `atempo` - pitch-preserving,
    unlike changing playback rate directly) for shadowing/scene_pipeline.py's slow-then-normal
    drill. The trim duration passed to `-t` is always the *source* (unstretched) span - `setpts`
    naturally extends the output duration afterward, so caption times must be scaled by 1/speed
    to land correctly on the stretched timeline (times stay as-is when speed == 1.0).

    `match.word_timings` covers every word actually spoken across the clip's full (padded) span,
    not just the searched phrase - search.py/scene_selector.py both populate it that way - so it
    may run to more words than fit on one subtitle line; group_word_timings splits it into
    several short caption lines instead of cramming everything onto one.
    """
    source_path = ensure_film_downloaded(film)

    time_scale = 1.0 / speed
    caption_groups = [
        [CaptionWord(word=wt.word, abs_start=wt.start * time_scale, abs_end=wt.end * time_scale) for wt in group]
        for group in group_word_timings(match.word_timings)
    ]
    ass_content = build_shadowing_ass_content(
        caption_groups,
        settings.shadowing_video_width,
        settings.shadowing_video_height,
        emphasis_scale=settings.shadowing_caption_emphasis_scale,
    )
    ass_path.write_text(ass_content, encoding="utf-8")

    duration = max(0.1, match.end_sec - match.start_sec)
    ass_arg = _escape_ffmpeg_filter_path(ass_path)

    # -t here lands as an OUTPUT option (it follows -i with no further -i before it), which caps
    # OUTPUT (post-filter) duration, not source duration. setpts stretches the timeline by
    # 1/speed, so the cutoff must be scaled the same way or a slowed-down clip gets truncated
    # partway through instead of playing out its full stretched length.
    output_duration = duration / speed

    vf_parts = [_letterbox_filter()]
    af_parts = []
    if speed != 1.0:
        vf_parts.append(f"setpts=PTS/{speed}")
        af_parts.append(f"atempo={speed}")  # preserves pitch, unlike a raw playback-rate change
    vf_parts.append(f"ass='{ass_arg}'")

    # A single input-side -ss (before -i) is both fast (container-level keyframe seek, not a
    # full decode-from-start) and frame-accurate for a decode+re-encode pipeline like this one -
    # confirmed empirically. A second -ss placed after -i (as an "accurate remainder" seek) was
    # tried here previously and silently broke the ass filter: the filter graph still sees the
    # original pre-seek absolute timestamps even though the muxed output looked correctly
    # zero-based, so subtitle events anchored at 0:00:00 never matched any frame and nothing
    # rendered - reproduced and fixed 2026-08-07. Do not reintroduce a second/output-side -ss
    # here without re-verifying captions actually show up on a real (non-synthetic) source.
    args = [
        "-ss",
        f"{match.start_sec:.3f}",
        "-i",
        str(source_path),
        "-t",
        f"{output_duration:.3f}",
        "-vf",
        ",".join(vf_parts),
    ]
    if af_parts:
        args += ["-af", ",".join(af_parts)]
    args += [*shared_encode_args(), str(output_path)]

    run_ffmpeg(args, description=f"clip render for {film.title} ({film.year}) at {speed}x")
