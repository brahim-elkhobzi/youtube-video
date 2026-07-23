from __future__ import annotations

from storyvid.models import StoryPlan

MIN_CHAPTERS_REQUIRED = 3
MIN_CHAPTER_GAP_SEC = 10.0


def _format_youtube_timestamp(seconds: float) -> str:
    total_seconds = int(seconds)  # floor, never round up past the moment the scene starts
    hours, rem = divmod(total_seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def build_chapters_text(plan: StoryPlan) -> str | None:
    """Return a YouTube auto-chapter-compatible block of 'M:SS Label' lines, or None if
    fewer than MIN_CHAPTERS_REQUIRED qualify (YouTube won't auto-detect chapters below that).
    """
    lines: list[str] = []
    last_emitted_sec = -MIN_CHAPTER_GAP_SEC  # so the first scene always qualifies

    for i, scene in enumerate(plan.scenes):
        timestamp_sec = 0.0 if i == 0 else (scene.video_start_sec or 0.0)
        if timestamp_sec - last_emitted_sec < MIN_CHAPTER_GAP_SEC:
            continue
        label = scene.chapter_title or f"Part {i + 1}"
        lines.append(f"{_format_youtube_timestamp(timestamp_sec)} {label}")
        last_emitted_sec = timestamp_sec

    if len(lines) < MIN_CHAPTERS_REQUIRED:
        return None
    return "\n".join(lines)
