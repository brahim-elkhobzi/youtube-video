from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

THUMB_WIDTH = 1280
THUMB_HEIGHT = 720

TITLE_COLOR = (255, 255, 255)
TITLE_STROKE_COLOR = (0, 0, 0)
BADGE_BG_COLOR = (168, 50, 210)
BADGE_TEXT_COLOR = (255, 255, 255)

# Windows system fonts, tried in order; falls back to Pillow's built-in font if none exist
# (e.g. on a non-Windows machine), so this never hard-fails the pipeline over a missing font.
_BOLD_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\Impact.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
]


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in _BOLD_FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if not current or draw.textlength(candidate, font=font) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _cover_resize(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """Resize+crop to exactly fill target dimensions (like CSS object-fit: cover)."""
    src_w, src_h = img.size
    src_ratio = src_w / src_h
    target_ratio = target_w / target_h

    if src_ratio > target_ratio:
        new_h = target_h
        new_w = round(new_h * src_ratio)
    else:
        new_w = target_w
        new_h = round(new_w / src_ratio)

    img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    return img.crop((left, top, left + target_w, top + target_h))


def compose_thumbnail(image_bytes: bytes, title_text: str, level_badge_text: str) -> bytes:
    """Overlay a bold title and a level badge on a generated hero image for a YouTube thumbnail."""
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img = _cover_resize(img, THUMB_WIDTH, THUMB_HEIGHT)
    draw = ImageDraw.Draw(img, "RGBA")

    # Dark gradient scrim at the bottom so white title text stays legible over any artwork.
    scrim_height = THUMB_HEIGHT // 2
    scrim = Image.new("RGBA", (THUMB_WIDTH, scrim_height), (0, 0, 0, 0))
    scrim_draw = ImageDraw.Draw(scrim)
    for y in range(scrim_height):
        alpha = round(180 * (y / scrim_height))
        scrim_draw.line([(0, y), (THUMB_WIDTH, y)], fill=(0, 0, 0, alpha))
    img.paste(scrim, (0, THUMB_HEIGHT - scrim_height), scrim)

    margin = 56
    max_text_width = THUMB_WIDTH - margin * 2
    font_size = 92
    font = _load_font(font_size)
    lines = _wrap_text(draw, title_text.upper(), font, max_text_width)
    while len(lines) > 2 and font_size > 48:
        font_size -= 6
        font = _load_font(font_size)
        lines = _wrap_text(draw, title_text.upper(), font, max_text_width)
    lines = lines[:2]

    line_height = round(font_size * 1.15)
    y = THUMB_HEIGHT - margin - line_height * len(lines)
    stroke_width = max(3, font_size // 18)
    for line in lines:
        draw.text(
            (margin, y), line, font=font, fill=TITLE_COLOR, stroke_width=stroke_width, stroke_fill=TITLE_STROKE_COLOR
        )
        y += line_height

    # Level badge, top-right rounded pill.
    badge_font = _load_font(40)
    badge_text = level_badge_text.upper()
    text_w = draw.textlength(badge_text, font=badge_font)
    pad_x, pad_y = 28, 16
    badge_w = round(text_w + pad_x * 2)
    badge_h = 40 + pad_y * 2
    badge_x1 = THUMB_WIDTH - margin - badge_w
    badge_y1 = margin
    draw.rounded_rectangle(
        [badge_x1, badge_y1, badge_x1 + badge_w, badge_y1 + badge_h],
        radius=badge_h // 2,
        fill=BADGE_BG_COLOR,
    )
    draw.text((badge_x1 + pad_x, badge_y1 + pad_y - 4), badge_text, font=badge_font, fill=BADGE_TEXT_COLOR)

    out = io.BytesIO()
    img.save(out, format="JPEG", quality=90)
    return out.getvalue()
