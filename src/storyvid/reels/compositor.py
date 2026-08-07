from __future__ import annotations

import io
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont

from storyvid.reels.illustrator import REEL_IMAGE_HEIGHT, REEL_IMAGE_WIDTH
from storyvid.thumbnail.compositor import _cover_resize

QUOTE_TEXT_COLOR = (255, 255, 255)
QUOTE_STROKE_COLOR = (0, 0, 0)
ATTRIBUTION_COLOR = (225, 225, 225)

# Arabic needs a font with glyphs at the Arabic Presentation Forms codepoints that
# arabic_reshaper maps to (U+FB50-FDFF, U+FE70-FEFF) - not every font has these, even fonts
# that otherwise "support Arabic" via OpenType GSUB shaping (which this Pillow build can't use -
# no raqm/HarfBuzz backend). DecoType Naskh is a genuine Arabic calligraphic font family; Tahoma
# is a well-established fallback with reliable presentation-forms coverage on Windows.
# Deliberately NO load_default() fallback (unlike thumbnail/compositor.py) - Pillow's built-in
# font has zero Arabic glyphs, so a silent fallback would render invisible/tofu boxes instead of
# degrading gracefully.
_ARABIC_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\DTNASKH0.TTF",
    r"C:\Windows\Fonts\tahoma.ttf",
]


def _load_arabic_font(size: int) -> ImageFont.FreeTypeFont:
    for path in _ARABIC_FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    raise RuntimeError(f"No Arabic-capable font found among: {', '.join(_ARABIC_FONT_CANDIDATES)}")


def _shape(text: str) -> str:
    """Reshape Arabic letters into correct positional (presentation) forms and reorder for
    right-to-left display. Call this on already-finalized (already word-wrapped) lines, not on
    a whole paragraph before wrapping - wrapping assumes logical/reading order, and reshaping a
    line independently produces the same letter-adjacency as reshaping the full paragraph would,
    since spaces between words break letter joining either way."""
    return get_display(arabic_reshaper.reshape(text))


def _wrap_arabic_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if not current or draw.textlength(_shape(candidate), font=font) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def compose_reel_frame(image_bytes: bytes, quote_arabic: str, attribution_arabic: str) -> bytes:
    """Overlay a right-aligned, correctly shaped Arabic quote + attribution on a generated
    hero illustration, producing one still frame for a vertical Instagram Reel."""
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img = _cover_resize(img, REEL_IMAGE_WIDTH, REEL_IMAGE_HEIGHT)
    draw = ImageDraw.Draw(img, "RGBA")

    margin = 48
    max_text_width = REEL_IMAGE_WIDTH - margin * 2

    font_size = 48
    font = _load_arabic_font(font_size)
    lines = _wrap_arabic_text(draw, quote_arabic, font, max_text_width)
    while len(lines) > 6 and font_size > 28:
        font_size -= 4
        font = _load_arabic_font(font_size)
        lines = _wrap_arabic_text(draw, quote_arabic, font, max_text_width)

    line_height = round(font_size * 1.4)
    attribution_font_size = round(font_size * 0.55)
    attribution_font = _load_arabic_font(attribution_font_size)
    attribution_line_height = round(attribution_font_size * 1.4)

    text_block_height = line_height * len(lines) + attribution_line_height
    # Center the quote block vertically, clear of the top/bottom UI overlap zones Instagram
    # typically draws over a 1080x1920-delivered reel - worth a real visual check in Instagram's
    # own share-preview before finalizing margins.
    y = (REEL_IMAGE_HEIGHT - text_block_height) // 2

    scrim_top = max(0, y - 40)
    scrim_bottom = min(REEL_IMAGE_HEIGHT, y + text_block_height + 40)
    scrim = Image.new("RGBA", (REEL_IMAGE_WIDTH, scrim_bottom - scrim_top), (0, 0, 0, 140))
    img.paste(scrim, (0, scrim_top), scrim)

    stroke_width = max(2, font_size // 14)
    for line in lines:
        shaped = _shape(line)
        text_w = draw.textlength(shaped, font=font)
        x = REEL_IMAGE_WIDTH - margin - text_w
        draw.text(
            (x, y), shaped, font=font, fill=QUOTE_TEXT_COLOR, stroke_width=stroke_width, stroke_fill=QUOTE_STROKE_COLOR
        )
        y += line_height

    shaped_attribution = _shape(attribution_arabic)
    attr_w = draw.textlength(shaped_attribution, font=attribution_font)
    draw.text(
        (REEL_IMAGE_WIDTH - margin - attr_w, y + 12),
        shaped_attribution,
        font=attribution_font,
        fill=ATTRIBUTION_COLOR,
        stroke_width=1,
        stroke_fill=QUOTE_STROKE_COLOR,
    )

    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()
