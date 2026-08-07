from __future__ import annotations

from dataclasses import dataclass

from storyvid.models import StoryPlan, WordTiming
from storyvid.video.kenburns import LEAD_PAD_SEC

MAX_WORDS_PER_LINE = 8
MIN_WORDS_BEFORE_SENTENCE_BREAK = 3
SENTENCE_END_CHARS = (".", "!", "?")


@dataclass
class CaptionWord:
    word: str
    abs_start: float
    abs_end: float


def group_word_timings(words: list[WordTiming]) -> list[list[WordTiming]]:
    """Group a flat, single-timeline list of WordTiming into short (~MAX_WORDS_PER_LINE) caption
    lines, breaking on sentence-ending punctuation where possible. Unlike build_caption_groups
    below, this isn't wired to StoryPlan/Scene absolute-timeline conversion - it just groups
    whatever word list it's given (a whole scene, a film-transcript window, one rendered clip's
    full spoken content), so shadowing/scene_selector.py and shadowing/clipper.py can both use it.
    """
    groups: list[list[WordTiming]] = []
    current: list[WordTiming] = []
    for w in words:
        current.append(w)
        ends_sentence = w.word.endswith(SENTENCE_END_CHARS)
        if len(current) >= MAX_WORDS_PER_LINE or (ends_sentence and len(current) >= MIN_WORDS_BEFORE_SENTENCE_BREAK):
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return groups


def build_caption_groups(plan: StoryPlan) -> list[list[CaptionWord]]:
    """Group every scene's word timings into short (~4-8 word) caption lines,
    converting scene-relative word times into absolute times in the final video.
    """
    groups: list[list[CaptionWord]] = []
    current: list[CaptionWord] = []

    for scene in plan.scenes:
        if scene.video_start_sec is None:
            raise RuntimeError("Scene timeline has not been resolved yet (video_start_sec is None)")
        clip_start = scene.video_start_sec + LEAD_PAD_SEC

        for wt in scene.word_timings:
            cw = CaptionWord(word=wt.word, abs_start=clip_start + wt.start, abs_end=clip_start + wt.end)
            current.append(cw)

            ends_sentence = wt.word.endswith(SENTENCE_END_CHARS)
            if len(current) >= MAX_WORDS_PER_LINE or (
                ends_sentence and len(current) >= MIN_WORDS_BEFORE_SENTENCE_BREAK
            ):
                groups.append(current)
                current = []

        # Don't carry a caption line across a scene boundary - flush whatever's left.
        if current:
            groups.append(current)
            current = []

    if current:
        groups.append(current)

    return groups
