from __future__ import annotations

import random

from storyvid.reels.models import SourceQuote

# Curated from Constance Garnett's public-domain English translations. Locations are given at
# Part/Book level (not exact chapter) since that's what can be stated with confidence from
# memory alone - spot-check exact wording/location against a real edition before wide use.
# Arabic titles are the standard published renderings, except where noted.
DOSTOEVSKY_QUOTES: list[SourceQuote] = [
    SourceQuote(
        english_text=(
            "Pain and suffering are always inevitable for a large intelligence and a deep "
            "heart. The really great men must, I think, have great sadness on earth."
        ),
        book_title_en="Crime and Punishment",
        book_title_ar="الجريمة والعقاب",
        location="Part 3",
        themes=["suffering", "greatness", "intelligence"],
    ),
    SourceQuote(
        english_text="To go wrong in one's own way is better than to go right in someone else's.",
        book_title_en="Crime and Punishment",
        book_title_ar="الجريمة والعقاب",
        location="Part 3",
        themes=["individuality", "freedom", "error"],
    ),
    SourceQuote(
        english_text="Man grows used to everything, the scoundrel!",
        book_title_en="Crime and Punishment",
        book_title_ar="الجريمة والعقاب",
        location="Part 1",
        themes=["human nature", "adaptation", "cynicism"],
    ),
    SourceQuote(
        english_text="I am a sick man... I am a spiteful man. I am an unattractive man.",
        book_title_en="Notes from Underground",
        # Standard Arabic rendering varies by publisher/edition - verify before wide use.
        book_title_ar="مذكرات من القبو",
        location="Part 1, opening line",
        themes=["alienation", "self-loathing", "isolation"],
    ),
    SourceQuote(
        english_text="Man is sometimes extraordinarily, passionately, in love with suffering.",
        book_title_en="Notes from Underground",
        book_title_ar="مذكرات من القبو",
        location="Part 1",
        themes=["suffering", "human nature", "paradox"],
    ),
    SourceQuote(
        english_text=(
            "Above all, don't lie to yourself. The man who lies to himself and listens to his "
            "own lie comes to a point that he cannot distinguish the truth within him, or "
            "around him, and so loses all respect for himself and for others."
        ),
        book_title_en="The Brothers Karamazov",
        book_title_ar="الإخوة كارامازوف",
        location="Book 6",
        themes=["truth", "self-deception", "integrity"],
    ),
]


def pick_quote(seed: str | None = None, index: int | None = None) -> SourceQuote:
    if index is not None:
        return DOSTOEVSKY_QUOTES[index]

    if seed:
        seed_lower = seed.lower()
        matches = [
            q
            for q in DOSTOEVSKY_QUOTES
            if seed_lower in q.book_title_en.lower() or any(seed_lower in t for t in q.themes)
        ]
        if matches:
            return random.choice(matches)

    return random.choice(DOSTOEVSKY_QUOTES)
