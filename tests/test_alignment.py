import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from storyvid.models import WordTiming
from storyvid.tts import alignment


def test_proportional_fallback_sums_to_total_duration():
    words = ["a", "supercalifragilistic", "the"]
    timings = alignment._proportional_fallback(words, total_duration=10.0)

    assert [w.word for w in timings] == words
    assert timings[0].start == 0.0
    assert abs(timings[-1].end - 10.0) < 1e-9
    # Longer words should get proportionally more time than short ones.
    durations = [t.end - t.start for t in timings]
    assert durations[1] > durations[0]
    assert durations[1] > durations[2]


def test_align_scene_audio_uses_asr_timing_when_word_count_matches():
    # ASR mis-transcribes a word ("dog" -> "dot") but the count still matches -
    # we should keep the ORIGINAL script word text, only borrowing ASR's timing.
    fake_asr = [
        WordTiming(word="Hi", start=0.0, end=0.3),
        WordTiming(word="dot", start=0.3, end=0.7),
    ]
    with patch.object(alignment, "_transcribe_word_timings", return_value=fake_asr):
        result = alignment.align_scene_audio(Path("fake.wav"), "Hi dog", total_duration=0.7)

    assert [w.word for w in result] == ["Hi", "dog"]
    assert result[1].start == 0.3
    assert result[1].end == 0.7


def test_align_scene_audio_falls_back_on_word_count_mismatch():
    fake_asr = [WordTiming(word="Hi", start=0.0, end=0.3)]  # ASR dropped a word
    with patch.object(alignment, "_transcribe_word_timings", return_value=fake_asr):
        result = alignment.align_scene_audio(Path("fake.wav"), "Hi dog there", total_duration=3.0)

    assert [w.word for w in result] == ["Hi", "dog", "there"]
    assert abs(result[-1].end - 3.0) < 1e-9


if __name__ == "__main__":
    test_proportional_fallback_sums_to_total_duration()
    test_align_scene_audio_uses_asr_timing_when_word_count_matches()
    test_align_scene_audio_falls_back_on_word_count_mismatch()
    print("all tests passed")
