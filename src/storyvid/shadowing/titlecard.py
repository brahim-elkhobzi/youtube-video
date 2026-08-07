from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw

from storyvid.settings import settings
from storyvid.shadowing.clipper import shared_encode_args
from storyvid.shadowing.models import PublicDomainFilm
from storyvid.thumbnail.compositor import _load_font, _wrap_text
from storyvid.video.ffmpeg_utils import run_ffmpeg

BG_COLOR = (10, 10, 10)
TEXT_COLOR = (255, 255, 255)
ACCENT_COLOR = (168, 50, 210)  # matches thumbnail/compositor.py's badge color for a consistent channel look


def blank_card() -> Image.Image:
    w, h = settings.shadowing_video_width, settings.shadowing_video_height
    return Image.new("RGB", (w, h), BG_COLOR)


def compose_movie_card(film: PublicDomainFilm) -> bytes:
    """Title + year, shown before each movie clip in a phrase group."""
    img = blank_card()
    draw = ImageDraw.Draw(img)
    w, h = img.size

    title_font = _load_font(round(h / 11))
    year_font = _load_font(round(h / 24))

    title_lines = _wrap_text(draw, film.title.upper(), title_font, round(w * 0.82))
    title_line_h = round(title_font.size * 1.25)
    year_text = str(film.year)

    block_h = title_line_h * len(title_lines) + round(year_font.size * 1.8)
    y = (h - block_h) // 2

    for line in title_lines:
        text_w = draw.textlength(line, font=title_font)
        draw.text(((w - text_w) / 2, y), line, font=title_font, fill=TEXT_COLOR)
        y += title_line_h

    y += round(year_font.size * 0.4)
    year_w = draw.textlength(year_text, font=year_font)
    draw.text(((w - year_w) / 2, y), year_text, font=year_font, fill=ACCENT_COLOR)

    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def compose_phrase_card(phrase: str, index: int, total: int) -> bytes:
    """The phrase itself, shown once before its group of movie clips."""
    img = blank_card()
    draw = ImageDraw.Draw(img)
    w, h = img.size

    label_font = _load_font(round(h / 24))
    phrase_font = _load_font(round(h / 10))

    label_text = f"PHRASE {index} OF {total}"
    phrase_lines = _wrap_text(draw, f'"{phrase}"', phrase_font, round(w * 0.82))
    phrase_line_h = round(phrase_font.size * 1.25)

    block_h = round(label_font.size * 1.8) + phrase_line_h * len(phrase_lines)
    y = (h - block_h) // 2

    label_w = draw.textlength(label_text, font=label_font)
    draw.text(((w - label_w) / 2, y), label_text, font=label_font, fill=ACCENT_COLOR)
    y += round(label_font.size * 1.8)

    for line in phrase_lines:
        line_w = draw.textlength(line, font=phrase_font)
        draw.text(((w - line_w) / 2, y), line, font=phrase_font, fill=TEXT_COLOR)
        y += phrase_line_h

    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def render_card_video(png_bytes: bytes, output_path: Path) -> None:
    """Render a still PNG to a short video clip with a synthesized silent stereo audio track.

    The silent track is required, not cosmetic: the final assembly's stream-copy concat-demuxer
    (pipeline.py, mirroring video/assemble.py:concat_clips) needs matching stream *layout* across
    every concatenated piece, and a video-only title card next to movie clips that have real
    audio will desync or fail to concat.
    """
    png_path = output_path.with_suffix(".png")
    png_path.write_bytes(png_bytes)
    duration = settings.shadowing_titlecard_duration_sec
    try:
        run_ffmpeg(
            [
                "-loop",
                "1",
                "-i",
                str(png_path),
                "-f",
                "lavfi",
                "-i",
                "anullsrc=r=48000:cl=stereo",
                "-t",
                f"{duration:.3f}",
                "-shortest",
                *shared_encode_args(),
                str(output_path),
            ],
            description="title card render",
        )
    finally:
        png_path.unlink(missing_ok=True)
