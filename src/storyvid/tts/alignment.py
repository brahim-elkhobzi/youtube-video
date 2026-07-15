from __future__ import annotations

from pathlib import Path

from faster_whisper import WhisperModel

from storyvid.models import WordTiming
from storyvid.settings import settings

_model: WhisperModel | None = None


def _get_model() -> WhisperModel:
    global _model
    if _model is None:
        _model = WhisperModel(settings.whisper_align_model, device="cpu", compute_type="int8")
    return _model


def _transcribe_word_timings(audio_path: Path) -> list[WordTiming]:
    model = _get_model()
    segments, _ = model.transcribe(str(audio_path), word_timestamps=True)
    timings: list[WordTiming] = []
    for segment in segments:
        for w in segment.words or []:
            timings.append(WordTiming(word=w.word.strip(), start=w.start, end=w.end))
    return timings


def _proportional_fallback(original_words: list[str], total_duration: float) -> list[WordTiming]:
    """Distribute original words evenly across the audio, weighted by word length
    (longer words roughly take longer to say). Used only when the ASR transcription's
    word count doesn't line up with the script, so we can't just borrow ASR boundaries."""
    weights = [max(len(w), 1) for w in original_words]
    total_weight = sum(weights) or 1
    timings: list[WordTiming] = []
    t = 0.0
    for word, weight in zip(original_words, weights):
        duration = total_duration * (weight / total_weight)
        timings.append(WordTiming(word=word, start=t, end=t + duration))
        t += duration
    return timings


def align_scene_audio(audio_path: Path, narration_text: str, total_duration: float) -> list[WordTiming]:
    """Derive word-level timings for locally-generated narration audio.

    Kokoro (like most open TTS models) doesn't return timestamps, so we transcribe the
    audio we just generated with a local Whisper model to recover word boundaries. The
    ASR transcription can mishear a word here and there, so we NEVER use its transcribed
    text for captions - only its timing. When the ASR word count matches the script's
    word count, we pair them positionally (by far the common case, since the TTS model
    read the script text verbatim). Otherwise we fall back to a proportional-duration
    estimate so a single ASR hiccup doesn't derail the whole scene's captions.
    """
    original_words = narration_text.split()
    asr_words = _transcribe_word_timings(audio_path)

    if len(asr_words) == len(original_words):
        return [
            WordTiming(word=original, start=asr.start, end=asr.end)
            for original, asr in zip(original_words, asr_words)
        ]

    return _proportional_fallback(original_words, total_duration)
