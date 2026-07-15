import json
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from storyvid.story import script_generator


def _make_scene(n_words: int) -> dict:
    return {
        "narration_text": " ".join(f"w{i}" for i in range(n_words)) + ".",
        "image_prompt_subject": "a scene",
    }


def test_enforces_word_count_band_via_trim_retry():
    # Initial script is way too long (needs trimming); the LLM's follow-up "trim" call
    # returns shorter narration that lands in-band.
    initial = {
        "title": "Test Story",
        "description": "desc",
        "tags": ["english", "story"],
        "style_bible": "watercolor picture book style",
        "scenes": [_make_scene(150) for _ in range(6)],
    }
    trimmed = {"scenes": [{"index": i, "narration_text": " ".join(f"x{j}" for j in range(80)) + "."} for i in range(6)]}

    calls = {"n": 0}

    def fake_chat_json(system_prompt, user_prompt, model=None):
        calls["n"] += 1
        if calls["n"] == 1:
            return json.dumps(initial)
        return json.dumps(trimmed)

    with patch.object(script_generator, "chat_json", side_effect=fake_chat_json):
        plan = script_generator.generate_story_plan("a test prompt")

    assert calls["n"] == 2, "expected exactly one trim retry call"
    assert plan.total_word_count == 6 * 80
    assert plan.scenes[0].image_prompt == "watercolor picture book style. Scene: a scene"


def test_no_retry_when_already_in_band():
    target_words = round(((3.0 + 5.0) / 2) * 140)  # matches default settings
    per_scene = target_words // 8
    data = {
        "title": "Test Story",
        "description": "desc",
        "tags": [],
        "style_bible": "style",
        "scenes": [_make_scene(per_scene) for _ in range(8)],
    }

    calls = {"n": 0}

    def fake_chat_json(system_prompt, user_prompt, model=None):
        calls["n"] += 1
        return json.dumps(data)

    with patch.object(script_generator, "chat_json", side_effect=fake_chat_json):
        script_generator.generate_story_plan("a test prompt")

    assert calls["n"] == 1, "should not have triggered a trim retry when already in band"


if __name__ == "__main__":
    test_enforces_word_count_band_via_trim_retry()
    test_no_retry_when_already_in_band()
    print("all tests passed")
