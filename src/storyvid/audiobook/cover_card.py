from __future__ import annotations

import io

from PIL import Image, ImageDraw

from storyvid.audiobook.models import AudiobookPlan
from storyvid.settings import settings
from storyvid.thumbnail.compositor import _load_font, _wrap_text

BG_COLOR = (10, 10, 10)
TEXT_COLOR = (255, 255, 255)
ACCENT_COLOR = (168, 50, 210)  # matches thumbnail/compositor.py's badge color for a consistent channel look

_MIN_BAR_FRACTION = 0.15  # how wide an image's letterbox bar must be (as a fraction of frame width) before text is placed inside it rather than scrimmed over the image itself


def _plain_card(w: int, h: int, plan: AudiobookPlan) -> Image.Image:
    """Plain generated title card (title + author + chapter, centered) - the fallback for any
    book without a confirmed real illustration (book_library.py's `illustration_url`)."""
    img = Image.new("RGB", (w, h), BG_COLOR)
    draw = ImageDraw.Draw(img)

    title_font = _load_font(round(h / 11))
    author_font = _load_font(round(h / 24))
    chapter_font = _load_font(round(h / 20))

    title_lines = _wrap_text(draw, plan.title.upper(), title_font, round(w * 0.8))
    title_line_h = round(title_font.size * 1.25)
    author_text = f"by {plan.author}"
    chapter_text = plan.chapter_title.upper()

    block_h = title_line_h * len(title_lines) + round(author_font.size * 1.8) + round(chapter_font.size * 1.8)
    y = (h - block_h) // 2

    for line in title_lines:
        text_w = draw.textlength(line, font=title_font)
        draw.text(((w - text_w) / 2, y), line, font=title_font, fill=TEXT_COLOR)
        y += title_line_h

    y += round(author_font.size * 0.4)
    author_w = draw.textlength(author_text, font=author_font)
    draw.text(((w - author_w) / 2, y), author_text, font=author_font, fill=TEXT_COLOR)
    y += round(author_font.size * 1.8)

    chapter_w = draw.textlength(chapter_text, font=chapter_font)
    draw.text(((w - chapter_w) / 2, y), chapter_text, font=chapter_font, fill=ACCENT_COLOR)
    return img


def _draw_text_block(draw: ImageDraw.ImageDraw, x0: int, x1: int, cy: int, plan: AudiobookPlan, h: int) -> None:
    """Draw title/author/chapter, wrapped to fit within [x0, x1], vertically centered on cy."""
    max_width = x1 - x0
    title_font = _load_font(round(h / 16))
    author_font = _load_font(round(h / 32))
    chapter_font = _load_font(round(h / 28))

    title_lines = _wrap_text(draw, plan.title.upper(), title_font, max_width)
    title_line_h = round(title_font.size * 1.25)
    author_text = f"by {plan.author}"
    chapter_text = plan.chapter_title.upper()

    block_h = title_line_h * len(title_lines) + round(author_font.size * 1.8) + round(chapter_font.size * 1.8)
    y = cy - block_h // 2

    for line in title_lines:
        text_w = draw.textlength(line, font=title_font)
        x = x0 + (max_width - text_w) / 2
        draw.text((x, y), line, font=title_font, fill=TEXT_COLOR, stroke_width=2, stroke_fill=(0, 0, 0))
        y += title_line_h

    y += round(author_font.size * 0.4)
    author_w = draw.textlength(author_text, font=author_font)
    draw.text((x0 + (max_width - author_w) / 2, y), author_text, font=author_font, fill=TEXT_COLOR, stroke_width=1, stroke_fill=(0, 0, 0))
    y += round(author_font.size * 1.8)

    chapter_w = draw.textlength(chapter_text, font=chapter_font)
    draw.text((x0 + (max_width - chapter_w) / 2, y), chapter_text, font=chapter_font, fill=ACCENT_COLOR, stroke_width=1, stroke_fill=(0, 0, 0))


def _illustrated_card(w: int, h: int, plan: AudiobookPlan, illustration_bytes: bytes) -> Image.Image:
    """Real Gutenberg illustration, fit (not cropped) into the frame so none of the artwork is
    lost, on the BG_COLOR canvas. Title/author/chapter text goes in whichever letterbox bar the
    fit leaves open (this book's portrait illustration against a landscape frame leaves wide
    side bars); if the image is close enough to the frame's own aspect ratio to leave no usable
    bar, fall back to a scrim overlaid on the image's top edge instead, well clear of the
    caption-safe area at the bottom of the frame.
    """
    img = Image.new("RGB", (w, h), BG_COLOR)
    illustration = Image.open(io.BytesIO(illustration_bytes)).convert("RGB")

    scale = min(w / illustration.width, h / illustration.height)
    new_w, new_h = round(illustration.width * scale), round(illustration.height * scale)
    illustration = illustration.resize((new_w, new_h), Image.Resampling.LANCZOS)
    off_x, off_y = (w - new_w) // 2, (h - new_h) // 2
    img.paste(illustration, (off_x, off_y))

    draw = ImageDraw.Draw(img, "RGBA")
    left_bar, right_bar = off_x, w - (off_x + new_w)

    if left_bar >= w * _MIN_BAR_FRACTION:
        _draw_text_block(draw, 0, left_bar, h // 2, plan, h)
    elif right_bar >= w * _MIN_BAR_FRACTION:
        _draw_text_block(draw, off_x + new_w, w, h // 2, plan, h)
    else:
        # No usable side bar (illustration's aspect ratio is close to the frame's own) - scrim
        # a band across the top third instead, staying well clear of captions at the bottom.
        scrim_h = round(h * 0.32)
        scrim = Image.new("RGBA", (w, scrim_h), (0, 0, 0, 0))
        scrim_draw = ImageDraw.Draw(scrim)
        for y in range(scrim_h):
            alpha = round(200 * (1 - y / scrim_h))
            scrim_draw.line([(0, y), (w, y)], fill=(0, 0, 0, alpha))
        img.paste(scrim, (0, 0), scrim)
        _draw_text_block(draw, round(w * 0.09), round(w * 0.91), round(scrim_h * 0.5), plan, h)

    return img


def compose_cover_card(plan: AudiobookPlan, illustration_bytes: bytes | None = None) -> bytes:
    """Static background image for the whole video: a real Gutenberg-hosted illustration when
    one is confirmed for this book (book_library.py's `illustration_url`), else a plain
    generated title card. Real cover art is deliberately NOT sourced from arbitrary places -
    cover art carries its own copyright separate from the text, and modern reprint covers are
    often not verifiably PD even when the underlying text is; only a per-title-verified
    Gutenberg-bundled illustration is used, never a generic web image.
    """
    w, h = settings.audiobook_video_width, settings.audiobook_video_height
    img = _illustrated_card(w, h, plan, illustration_bytes) if illustration_bytes else _plain_card(w, h, plan)

    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()
