from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw

from storyvid.settings import settings
from storyvid.shadowing.clipper import shared_encode_args
from storyvid.shadowing.models import PublicDomainFilm
from storyvid.shadowing.stress import mark_stress, rhythm_pattern
from storyvid.thumbnail.compositor import _load_font, _wrap_text
from storyvid.video.ffmpeg_utils import run_ffmpeg

BG_COLOR = (10, 10, 10)
TEXT_COLOR = (255, 255, 255)
ACCENT_COLOR = (168, 50, 210)  # matches thumbnail/compositor.py's badge color for a consistent channel look
STRESS_COLOR = (255, 221, 0)  # matches the shadowing caption's yellow, for visual continuity
UNSTRESSED_COLOR = (130, 130, 130)
USAGE_NOTE_COLOR = (255, 140, 0)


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


def _wrap_stress_words(draw, words, stressed, stressed_font, unstressed_font, max_width):
    """Lay words of two different font sizes onto lines, wrapping at max_width - _wrap_text
    from thumbnail/compositor.py assumes one uniform font, which doesn't work here since
    stressed/unstressed words render at different sizes on the same line."""
    space_w = draw.textlength(" ", font=unstressed_font)
    lines: list[list[tuple[str, bool]]] = []
    current: list[tuple[str, bool]] = []
    current_width = 0.0
    for word, is_stressed in zip(words, stressed):
        font = stressed_font if is_stressed else unstressed_font
        word_w = draw.textlength(word, font=font)
        add_w = word_w if not current else word_w + space_w
        if current and current_width + add_w > max_width:
            lines.append(current)
            current, current_width, add_w = [], 0.0, word_w
        current.append((word, is_stressed))
        current_width += add_w
    if current:
        lines.append(current)
    return lines


def compose_stress_card(phrase: str, usage_note: str | None = None) -> bytes:
    """Shown after a phrase's clip(s): the phrase with content words marked as stressed
    (larger, yellow - matching the caption emphasis color) and function words unstressed
    (smaller, dim gray), a simple da/DA rhythm line underneath, and - if available - a short
    LLM-generated note on when/how the phrase is actually used (storyvid.shadowing.
    phrase_explainer; best-effort, so the card still works fine without it). Stress marking
    uses the standard ESL "sentence stress" teaching rule (storyvid.shadowing.stress) - a
    supplementary teaching aid, not phonetic syllable-level stress analysis.
    """
    img = blank_card()
    draw = ImageDraw.Draw(img)
    w, h = img.size

    label_font = _load_font(round(h / 24))
    stressed_font = _load_font(round(h / 11))
    unstressed_font = _load_font(round(h / 16))
    rhythm_font = _load_font(round(h / 20))
    usage_font = _load_font(round(h / 28))

    words = phrase.split()
    stressed = mark_stress(words)
    max_width = round(w * 0.82)
    lines = _wrap_stress_words(draw, words, stressed, stressed_font, unstressed_font, max_width)

    usage_lines = _wrap_text(draw, usage_note, usage_font, max_width) if usage_note else []
    usage_line_h = round(usage_font.size * 1.3)

    label_text = "STRESS & RHYTHM"
    line_h = round(stressed_font.size * 1.3)
    block_h = (
        round(label_font.size * 1.8)
        + line_h * len(lines)
        + round(rhythm_font.size * 1.8)
        + (round(usage_font.size * 1.0) + usage_line_h * len(usage_lines) if usage_lines else 0)
    )
    y = (h - block_h) // 2

    label_w = draw.textlength(label_text, font=label_font)
    draw.text(((w - label_w) / 2, y), label_text, font=label_font, fill=ACCENT_COLOR)
    y += round(label_font.size * 1.8)

    for line in lines:
        space_w = draw.textlength(" ", font=unstressed_font)
        widths = [draw.textlength(word, font=stressed_font if s else unstressed_font) for word, s in line]
        line_w = sum(widths) + space_w * (len(line) - 1)
        x = (w - line_w) / 2
        for (word, is_stressed), word_w in zip(line, widths):
            font = stressed_font if is_stressed else unstressed_font
            color = STRESS_COLOR if is_stressed else UNSTRESSED_COLOR
            draw.text((x, y), word, font=font, fill=color)
            x += word_w + space_w
        y += line_h

    y += round(rhythm_font.size * 0.5)
    rhythm_text = rhythm_pattern(stressed)
    rhythm_w = draw.textlength(rhythm_text, font=rhythm_font)
    draw.text(((w - rhythm_w) / 2, y), rhythm_text, font=rhythm_font, fill=TEXT_COLOR)
    y += round(rhythm_font.size * 1.3)

    if usage_lines:
        y += round(usage_font.size * 0.6)
        for line in usage_lines:
            line_w = draw.textlength(line, font=usage_font)
            draw.text(((w - line_w) / 2, y), line, font=usage_font, fill=USAGE_NOTE_COLOR)
            y += usage_line_h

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
