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


def build_ass_content(plan: StoryPlan) -> str:
    groups = build_caption_groups(plan)

    header = ASS_HEADER_TEMPLATE.format(
        width=settings.video_width,
        height=settings.video_height,
        fontsize=max(36, settings.video_height // 18),
        marginv=max(40, settings.video_height // 15),
    )

    lines = [header]
    for group in groups:
        start = _format_ass_time(group[0].abs_start)
        end = _format_ass_time(group[-1].abs_end)
        text = _karaoke_line(group)
        lines.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}\n")

    return "".join(lines)
