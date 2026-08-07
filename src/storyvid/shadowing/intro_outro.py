from __future__ import annotations

import io
from pathlib import Path

from PIL import ImageDraw

from storyvid.shadowing.models import PublicDomainFilm
from storyvid.shadowing.titlecard import ACCENT_COLOR, TEXT_COLOR, blank_card, render_card_video
from storyvid.thumbnail.compositor import _load_font, _wrap_text


def compose_intro_card(num_phrases: int, clips_per_phrase: int) -> bytes:
    img = blank_card()
    draw = ImageDraw.Draw(img)
    w, h = img.size

    title_font = _load_font(round(h / 9))
    sub_font = _load_font(round(h / 22))

    title_lines = _wrap_text(draw, "LEARN ENGLISH THROUGH MOVIES", title_font, round(w * 0.82))
    sub_text = f"{num_phrases} phrases - {clips_per_phrase} real movie scenes each"

    title_line_h = round(title_font.size * 1.25)
    block_h = title_line_h * len(title_lines) + round(sub_font.size * 1.8)
    y = (h - block_h) // 2

    for line in title_lines:
        text_w = draw.textlength(line, font=title_font)
        draw.text(((w - text_w) / 2, y), line, font=title_font, fill=TEXT_COLOR)
        y += title_line_h

    y += round(sub_font.size * 0.4)
    sub_w = draw.textlength(sub_text, font=sub_font)
    draw.text(((w - sub_w) / 2, y), sub_text, font=sub_font, fill=ACCENT_COLOR)

    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def compose_outro_card() -> bytes:
    img = blank_card()
    draw = ImageDraw.Draw(img)
    w, h = img.size

    font = _load_font(round(h / 10))
    lines = _wrap_text(draw, "LIKE & SUBSCRIBE FOR MORE", font, round(w * 0.82))
    line_h = round(font.size * 1.25)
    y = (h - line_h * len(lines)) // 2
    for line in lines:
        text_w = draw.textlength(line, font=font)
        draw.text(((w - text_w) / 2, y), line, font=font, fill=TEXT_COLOR)
        y += line_h

    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def compose_scene_intro_card(film: PublicDomainFilm, num_phrases: int, speed: float) -> bytes:
    img = blank_card()
    draw = ImageDraw.Draw(img)
    w, h = img.size

    title_font = _load_font(round(h / 11))
    sub_font = _load_font(round(h / 24))

    title_lines = _wrap_text(draw, f"{film.title.upper()} ({film.year})", title_font, round(w * 0.82))
    sub_text = f"{num_phrases} lines - slow ({round(speed * 100)}% speed) then natural"

    title_line_h = round(title_font.size * 1.25)
    block_h = title_line_h * len(title_lines) + round(sub_font.size * 1.8)
    y = (h - block_h) // 2

    for line in title_lines:
        text_w = draw.textlength(line, font=title_font)
        draw.text(((w - text_w) / 2, y), line, font=title_font, fill=TEXT_COLOR)
        y += title_line_h

    y += round(sub_font.size * 0.4)
    sub_w = draw.textlength(sub_text, font=sub_font)
    draw.text(((w - sub_w) / 2, y), sub_text, font=sub_font, fill=ACCENT_COLOR)

    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def compose_repeat_intro_card(film: PublicDomainFilm, num_phrases: int, speeds: list[float]) -> bytes:
    img = blank_card()
    draw = ImageDraw.Draw(img)
    w, h = img.size

    title_font = _load_font(round(h / 11))
    sub_font = _load_font(round(h / 24))

    title_lines = _wrap_text(draw, f"{film.title.upper()} ({film.year})", title_font, round(w * 0.82))
    speed_labels = "-".join("SLOW" if s < 1.0 else "NORMAL" for s in speeds)
    sub_text = f"{num_phrases} phrases - each repeated {len(speeds)}x ({speed_labels})"

    title_line_h = round(title_font.size * 1.25)
    block_h = title_line_h * len(title_lines) + round(sub_font.size * 1.8)
    y = (h - block_h) // 2

    for line in title_lines:
        text_w = draw.textlength(line, font=title_font)
        draw.text(((w - text_w) / 2, y), line, font=title_font, fill=TEXT_COLOR)
        y += title_line_h

    y += round(sub_font.size * 0.4)
    sub_w = draw.textlength(sub_text, font=sub_font)
    draw.text(((w - sub_w) / 2, y), sub_text, font=sub_font, fill=ACCENT_COLOR)

    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def render_intro(output_path: Path, num_phrases: int, clips_per_phrase: int) -> None:
    render_card_video(compose_intro_card(num_phrases, clips_per_phrase), output_path)


def render_outro(output_path: Path) -> None:
    render_card_video(compose_outro_card(), output_path)


def render_scene_intro(output_path: Path, film: PublicDomainFilm, num_phrases: int, speed: float) -> None:
    render_card_video(compose_scene_intro_card(film, num_phrases, speed), output_path)


def render_repeat_intro(output_path: Path, film: PublicDomainFilm, num_phrases: int, speeds: list[float]) -> None:
    render_card_video(compose_repeat_intro_card(film, num_phrases, speeds), output_path)
