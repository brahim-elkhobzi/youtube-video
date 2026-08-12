from __future__ import annotations

from pathlib import Path

from storyvid.audiobook.models import BookChunk
from storyvid.settings import settings
from storyvid.subtitles.ass_builder import build_audiobook_ass_content
from storyvid.subtitles.chunker import CaptionWord, group_word_timings
from storyvid.video.ffmpeg_utils import run_ffmpeg

# Small, unlike video/kenburns.py's 0.3s - chunk boundaries are already sentence/paragraph
# breaks (not mid-word cuts), this just prevents an audibly abrupt cut between two
# independently-generated TTS calls.
LEAD_PAD_SEC = 0.15
TRAIL_PAD_SEC = 0.15


def shared_encode_args() -> list[str]:
    """Args shared by every chunk clip render so they never drift from each other - required
    because the final assembly (assemble.py:concat_clips) uses ffmpeg's stream-copy
    concat-demuxer, which needs byte-for-byte matching codec/resolution/fps/audio-layout across
    every concatenated piece.
    """
    return [
        "-r",
        str(settings.audiobook_video_fps),
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-tune",
        "stillimage",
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


def _escape_ffmpeg_filter_path(path: Path) -> str:
    p = str(path.resolve()).replace("\\", "/")
    return p.replace(":", "\\:")


def render_chunk_clip(cover_path: Path, chunk: BookChunk, ass_path: Path, output_path: Path) -> float:
    """Render one chunk's static-image + narration-audio + burned-in-captions clip.

    No Ken Burns/zoompan (needlessly expensive per-frame for a plain reading video) and no
    `-ss` seeking anywhere - each chunk's audio is its own dedicated WAV starting at t=0, so
    this sidesteps by construction the bug class documented in shadowing/clipper.py (a second
    output-side -ss after -i silently broke the ass filter's timestamp matching on real video).
    Captions are burned in per-chunk (not one final whole-video pass) so the final assembly
    stays a pure stream-copy concat regardless of total video length.
    """
    width, height = settings.audiobook_video_width, settings.audiobook_video_height

    caption_groups = [
        [CaptionWord(word=wt.word, abs_start=wt.start + LEAD_PAD_SEC, abs_end=wt.end + LEAD_PAD_SEC) for wt in group]
        for group in group_word_timings(chunk.word_timings)
    ]
    ass_content = build_audiobook_ass_content(caption_groups, width, height)
    ass_path.write_text(ass_content, encoding="utf-8")
    ass_arg = _escape_ffmpeg_filter_path(ass_path)

    total_duration = chunk.duration_sec + LEAD_PAD_SEC + TRAIL_PAD_SEC
    lead_ms = int(LEAD_PAD_SEC * 1000)

    args = [
        "-loop",
        "1",
        "-i",
        str(cover_path),
        "-i",
        str(chunk.audio_path),
        "-filter_complex",
        f"[0:v]scale={width}:{height},ass='{ass_arg}'[vout];"
        f"[1:a]adelay={lead_ms}|{lead_ms},apad=pad_dur={TRAIL_PAD_SEC}[aout]",
        "-map",
        "[vout]",
        "-map",
        "[aout]",
        "-t",
        f"{total_duration:.3f}",
        *shared_encode_args(),
        str(output_path),
    ]
    run_ffmpeg(args, description=f"chunk {chunk.index} clip render")
    return total_duration
