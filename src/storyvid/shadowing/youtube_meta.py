from __future__ import annotations

from storyvid.shadowing.models import ScenePlan

TAGS = [
    "learn english",
    "english through movies",
    "shadowing practice",
    "english listening practice",
    "english pronunciation practice",
    "english speaking practice",
    "english conversation",
    "american english",
    "learn english with movies",
    "english for beginners",
]


def build_scene_title(plan: ScenePlan) -> str:
    return f"Learn English With Movies - {plan.film_title} ({plan.film_year}) | Shadowing Practice"


def build_scene_description(plan: ScenePlan) -> str:
    speed_desc = " then ".join(f"{round(s * 100)}%" for s in plan.speeds)
    return (
        f"Learn real spoken English with authentic movie dialogue! In this lesson we go through "
        f"a scene from the public-domain classic {plan.film_title} ({plan.film_year}) line by "
        f"line - each line is repeated at {speed_desc} speed, with word-by-word captions and a "
        f"stress & rhythm breakdown after every line, to help you speak with natural English "
        f"rhythm.\n\n"
        f"Movie: {plan.film_title} ({plan.film_year}) - Public Domain\n"
        f"{len(plan.phrases)} real English phrases from natural movie dialogue\n"
        f"Each phrase: {len(plan.speeds)}x repeats ({speed_desc}) + stress/rhythm explanation\n\n"
        f"Perfect for improving your listening, pronunciation, and natural English rhythm.\n\n"
        f"learn english, learn english fast, english through movies, shadowing practice, "
        f"english conversation practice, english speaking practice, improve english listening, "
        f"english pronunciation practice, learn english naturally, spoken english, american "
        f"english, real english conversations, english vocabulary, authentic english dialogue, "
        f"english for beginners"
    )


def build_scene_tags(plan: ScenePlan) -> list[str]:
    return [*TAGS, plan.film_title.lower()]
