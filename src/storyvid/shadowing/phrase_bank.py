from __future__ import annotations

import random

# Common, high-frequency conversational English lines - short enough and generic enough that
# they have a reasonable chance of turning up verbatim (or near-verbatim) in dialogue-heavy
# films, which is what src/storyvid/shadowing/search.py needs. Curated by hand, not generated -
# expand this list over time as the film library (film_library.py) grows and you find out which
# phrases actually get matches.
PHRASE_BANK: list[str] = [
    "I hate you",
    "I love you",
    "I don't know",
    "Get out of here",
    "What are you doing",
    "Are you kidding me",
    "Leave me alone",
    "I need your help",
    "Where have you been",
    "I can't believe this",
    "What's going on",
    "I'm sorry",
    "Are you okay",
    "I don't care",
    "Come with me",
    "I have to go",
    "What do you want",
    "I trust you",
    "You're wrong",
    "I'll be right back",
]


def pick_phrases(seed: str = "", count: int = 5, exclude: set[str] | None = None) -> list[str]:
    """Pick `count` distinct phrases from the bank, skipping anything in `exclude`.

    `seed` seeds the RNG so the same seed reproduces the same selection (mirrors
    reels/quotes.py's seed-based reproducibility), not a keyword filter.
    """
    exclude = exclude or set()
    pool = [p for p in PHRASE_BANK if p not in exclude]
    rng = random.Random(seed) if seed else random.Random()
    rng.shuffle(pool)
    return pool[:count]
