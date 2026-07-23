from __future__ import annotations

import json

from storyvid.models import Scene, StoryPlan
from storyvid.settings import settings
from storyvid.story.openrouter_client import chat_json
from storyvid.story.prompt_templates import (
    TRIM_SYSTEM_PROMPT,
    USER_PROMPT_TEMPLATE,
    build_system_prompt,
    build_trim_user_prompt,
)

MAX_TRIM_RETRIES = 2
BAND_FRACTION = 0.12  # +/- 12% around the target is acceptable


def _parse_json_defensive(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.startswith("json"):
            raw = raw[4:]
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(raw[start : end + 1])
        raise RuntimeError(f"Could not parse LLM JSON output: {e}") from e


def _word_count(scenes: list[Scene]) -> int:
    return sum(len(s.narration_text.split()) for s in scenes)


def _finalize_image_prompts(plan: StoryPlan) -> None:
    for scene in plan.scenes:
        scene.image_prompt = f"{plan.style_bible}. Scene: {scene.image_prompt_subject}"


def generate_story_plan(prompt: str, level: str | None = None) -> StoryPlan:
    level = level or settings.story_level
    target_minutes_mid = (settings.target_minutes_min + settings.target_minutes_max) / 2
    target_words = round(target_minutes_mid * settings.target_wpm)
    min_words = round(settings.target_minutes_min * settings.target_wpm * (1 - BAND_FRACTION / 2))
    max_words = round(settings.target_minutes_max * settings.target_wpm * (1 + BAND_FRACTION / 2))

    user_prompt = USER_PROMPT_TEMPLATE.format(
        prompt=prompt,
        target_words=target_words,
        min_words=min_words,
        max_words=max_words,
        wpm=settings.target_wpm,
    )
    raw = chat_json(build_system_prompt(level), user_prompt)
    data = _parse_json_defensive(raw)

    scenes = [
        Scene(
            index=i,
            narration_text=s["narration_text"].strip(),
            image_prompt_subject=s["image_prompt_subject"].strip(),
            chapter_title=s.get("chapter_title", "").strip(),
        )
        for i, s in enumerate(data["scenes"])
    ]

    plan = StoryPlan(
        prompt=prompt,
        title=data["title"].strip(),
        description=data["description"].strip(),
        tags=[t.strip() for t in data.get("tags", [])],
        seo_hashtags=[h.strip().lstrip("#").lower() for h in data.get("seo_hashtags", [])],
        level=level,
        style_bible=data["style_bible"].strip(),
        thumbnail_title=data.get("thumbnail_title", "").strip(),
        thumbnail_image_prompt=data.get("thumbnail_image_prompt", "").strip(),
        target_minutes_min=settings.target_minutes_min,
        target_minutes_max=settings.target_minutes_max,
        target_wpm=settings.target_wpm,
        scenes=scenes,
    )

    plan = _enforce_word_count(plan, target_words, min_words, max_words)
    _finalize_image_prompts(plan)
    return plan


def _enforce_word_count(plan: StoryPlan, target_words: int, min_words: int, max_words: int) -> StoryPlan:
    for _ in range(MAX_TRIM_RETRIES):
        current = _word_count(plan.scenes)
        if min_words <= current <= max_words:
            return plan

        scenes_payload = json.dumps(
            [{"index": s.index, "narration_text": s.narration_text} for s in plan.scenes]
        )
        raw = chat_json(
            TRIM_SYSTEM_PROMPT,
            build_trim_user_prompt(scenes_payload, current, target_words),
        )
        try:
            revised = _parse_json_defensive_list(raw)
        except Exception:
            break

        by_index = {r["index"]: r["narration_text"].strip() for r in revised}
        for scene in plan.scenes:
            if scene.index in by_index:
                scene.narration_text = by_index[scene.index]

    final_count = _word_count(plan.scenes)
    if not (min_words <= final_count <= max_words):
        print(
            f"[warning] story word count ({final_count}) is outside the target band "
            f"({min_words}-{max_words}); proceeding anyway. Actual video duration will be "
            f"ground-truthed after narration is generated."
        )
    return plan


def _parse_json_defensive_list(raw: str) -> list[dict]:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.startswith("json"):
            raw = raw[4:]
    data = json.loads(raw)
    if isinstance(data, dict):
        for value in data.values():
            if isinstance(value, list):
                return value
        raise RuntimeError("Expected a JSON array of revised scenes")
    return data
