from __future__ import annotations

from storyvid.models import StoryPlan
from storyvid.youtube.chapters import build_chapters_text

MAX_DESCRIPTION_CHARS = 5000  # YouTube's hard limit; defensive truncation only


def build_final_description(plan: StoryPlan) -> str:
    """Assemble the text actually sent to YouTube: the script's description, plus an
    auto-chapters block (if enough scenes qualify) and hashtags (if any) appended after it.

    Does not mutate plan.description, so resuming a run always re-derives chapters from
    current timing data, and hand-editing script.json's description still works as the
    hook/body base that this gets appended to.
    """
    parts = [plan.description.strip()]

    chapters_text = build_chapters_text(plan)
    if chapters_text is not None:
        parts.append(f"Chapters:\n{chapters_text}")

    if plan.seo_hashtags:
        parts.append(" ".join(f"#{tag}" for tag in plan.seo_hashtags))

    return "\n\n".join(parts)[:MAX_DESCRIPTION_CHARS]
