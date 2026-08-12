from __future__ import annotations

from storyvid.audiobook.models import AudiobookPlan

TAGS = [
    "audiobook",
    "ai narration",
    "public domain",
    "classic literature",
    "free audiobook",
    "book reading",
    "ai audiobook",
]


def build_audiobook_title(plan: AudiobookPlan) -> str:
    return f"{plan.title} by {plan.author} - {plan.chapter_title} (AI Narrated Audiobook)"


def build_audiobook_description(plan: AudiobookPlan) -> str:
    return (
        f"An AI-narrated reading of {plan.chapter_title} from \"{plan.title}\" by {plan.author}, "
        f"a work in the public domain.\n\n"
        f"Book: {plan.title} by {plan.author}\n"
        f"Chapter: {plan.chapter_title}\n\n"
        f"This is a free, AI-generated narration of a public-domain text - no copyright claims "
        f"are made on the original work.\n\n"
        f"audiobook, ai narration, public domain, classic literature, free audiobook, "
        f"{plan.title.lower()}, {plan.author.lower()}"
    )


def build_audiobook_tags(plan: AudiobookPlan) -> list[str]:
    return [*TAGS, plan.title.lower(), plan.author.lower()]
