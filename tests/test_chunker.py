import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from storyvid.models import Scene, StoryPlan, WordTiming
from storyvid.subtitles.chunker import MAX_WORDS_PER_LINE, build_caption_groups
from storyvid.video.assemble import resolve_timeline


def _plan_with_words(text: str) -> StoryPlan:
    t = 0.0
    timings = []
    for w in text.split():
        timings.append(WordTiming(word=w, start=t, end=t + 0.3))
        t += 0.3
    scene = Scene(index=0, narration_text=text, duration_sec=t, word_timings=timings)
    plan = StoryPlan(
        prompt="p", title="t", description="d",
        target_minutes_min=3, target_minutes_max=5, target_wpm=140, scenes=[scene],
    )
    resolve_timeline(plan)
    return plan


def test_group_size_capped():
    text = " ".join(f"word{i}" for i in range(20))
    plan = _plan_with_words(text)
    groups = build_caption_groups(plan)
    assert all(len(g) <= MAX_WORDS_PER_LINE for g in groups)
    assert sum(len(g) for g in groups) == 20


def test_sentence_end_breaks_group_early():
    text = "Hi there little friend. This is a much longer sentence that keeps going on"
    plan = _plan_with_words(text)
    groups = build_caption_groups(plan)
    assert groups[0][-1].word == "friend."
    assert len(groups[0]) < MAX_WORDS_PER_LINE


if __name__ == "__main__":
    test_group_size_capped()
    test_sentence_end_breaks_group_early()
    print("all tests passed")
