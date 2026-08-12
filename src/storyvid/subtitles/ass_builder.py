from __future__ import annotations

from storyvid.models import StoryPlan
from storyvid.settings import settings
from storyvid.subtitles.chunker import CaptionWord, build_caption_groups

ASS_HEADER_TEMPLATE = """[Script Info]
Title: Story captions
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
PlayResX: {width}
PlayResY: {height}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{fontsize},&H00FFFFFF,&H000080FF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,3,3,0,2,60,60,{marginv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

# Yellow text, thick black outline, no box (BorderStyle=1) - overlaid directly on the video
# rather than in a dedicated bar. PrimaryColour == SecondaryColour (both yellow) so the karaoke
# \k timing tags still drive per-word emphasis timing but produce no visible color transition -
# just flat yellow throughout, matching the reference "impact caption" style.
SHADOWING_ASS_HEADER_TEMPLATE = """[Script Info]
Title: Shadowing captions
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
PlayResX: {width}
PlayResY: {height}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{fontsize},&H0000FFFF,&H0000FFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,4,2,2,60,60,{marginv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _format_ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    total_cs = round(seconds * 100)
    hours, rem = divmod(total_cs, 360000)
    minutes, rem = divmod(rem, 6000)
    secs, cs = divmod(rem, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{cs:02d}"


def _karaoke_line(words: list[CaptionWord]) -> str:
    line_start = words[0].abs_start
    cursor = line_start
    parts: list[str] = []
    for w in words:
        duration_cs = max(1, round((w.abs_end - cursor) * 100))
        parts.append(f"{{\\k{duration_cs}}}{w.word}")
        cursor = w.abs_end
    return " ".join(parts)


def _karaoke_line_emphasized(words: list[CaptionWord], base_fontsize: int, emphasis_fontsize: int) -> str:
    """Same karaoke timing as _karaoke_line, but renders the line's last word at
    `emphasis_fontsize` - the "punchline word gets bigger" look from trending short-form
    caption styles."""
    cursor = words[0].abs_start
    last_idx = len(words) - 1
    parts: list[str] = []
    for i, w in enumerate(words):
        duration_cs = max(1, round((w.abs_end - cursor) * 100))
        size = emphasis_fontsize if i == last_idx else base_fontsize
        parts.append(f"{{\\k{duration_cs}\\fs{size}}}{w.word}")
        cursor = w.abs_end
    return " ".join(parts)


def _dialogue_lines(groups: list[list[CaptionWord]]) -> str:
    lines = []
    for group in groups:
        start = _format_ass_time(group[0].abs_start)
        end = _format_ass_time(group[-1].abs_end)
        text = _karaoke_line(group)
        lines.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}\n")
    return "".join(lines)


def build_ass_content(plan: StoryPlan) -> str:
    groups = build_caption_groups(plan)

    header = ASS_HEADER_TEMPLATE.format(
        width=settings.video_width,
        height=settings.video_height,
        fontsize=max(36, settings.video_height // 18),
        marginv=max(40, settings.video_height // 15),
    )

    return header + _dialogue_lines(groups)


def _plain_dialogue_lines(groups: list[list[CaptionWord]]) -> str:
    lines = []
    for group in groups:
        start = _format_ass_time(group[0].abs_start)
        end = _format_ass_time(group[-1].abs_end)
        text = " ".join(w.word for w in group)
        lines.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}\n")
    return "".join(lines)


def build_audiobook_ass_content(groups: list[list[CaptionWord]], width: int, height: int) -> str:
    """Standalone ASS builder for audiobook/clip_render.py's per-chunk clips: reuses the main
    pipeline's plain white-text/semi-transparent-box style (ASS_HEADER_TEMPLATE) - continuous
    long-form reading wants plain readable subtitles, not the shadowing/ package's yellow
    "impact caption" emphasis style. Takes pre-built groups directly (like
    build_shadowing_ass_content below) since audiobook chunks have no StoryPlan/Scene to convert
    absolute timing from.

    Deliberately renders PLAIN whole-line text with no \\k karaoke word-by-word color
    progression, unlike build_ass_content/build_shadowing_ass_content: confirmed 2026-08-12 that
    libass's per-word \\k highlight renders incorrectly against this feature's static
    `-loop 1` looped-image video source (clip_render.py) - the highlighted word range froze for
    several seconds at a time instead of advancing word-by-word, verified via a continuous
    frame-by-frame decode sequence (not a seek artifact). Nothing else in this codebase combines
    progressive \\k color with a looped-image source (the main pipeline burns captions onto real
    Ken Burns video; shadowing's \\k never produces a visible color change since its Primary/
    Secondary colors are identical by design), so this is scoped to audiobook only. Line-level
    timing (which line of text is shown when) is unaffected and confirmed correct - only the
    within-line per-word color highlight was broken.
    """
    header = ASS_HEADER_TEMPLATE.format(
        width=width,
        height=height,
        fontsize=max(36, height // 18),
        marginv=max(40, height // 15),
    )
    return header + _plain_dialogue_lines(groups)


def build_shadowing_ass_content(groups: list[list[CaptionWord]], width: int, height: int, emphasis_scale: float) -> str:
    """Build a standalone ASS file for shadowing/clipper.py's clips: yellow bold text with a
    black outline overlaid directly on the video (no box, no dedicated bar - unlike
    build_ass_content() above, which is the main pipeline's white-on-box style), with each
    line's last word rendered larger for emphasis. Takes several groups (not just one line)
    because a clip's full spoken content - including the second or so of lead-in/lead-out
    padding around the searched phrase - can run past what fits on one line.
    """
    base_fontsize = max(36, height // 18)
    emphasis_fontsize = round(base_fontsize * emphasis_scale)
    header = SHADOWING_ASS_HEADER_TEMPLATE.format(
        width=width,
        height=height,
        fontsize=base_fontsize,
        marginv=max(40, height // 15),
    )

    lines = []
    for group in groups:
        start = _format_ass_time(group[0].abs_start)
        end = _format_ass_time(group[-1].abs_end)
        text = _karaoke_line_emphasized(group, base_fontsize, emphasis_fontsize)
        lines.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}\n")

    return header + "".join(lines)
