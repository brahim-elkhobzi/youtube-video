from __future__ import annotations

import difflib
import re
from pathlib import Path

from faster_whisper import WhisperModel

from storyvid.models import WordTiming
from storyvid.settings import settings

_model: WhisperModel | None = None

_NORMALIZE_RE = re.compile(r"[^a-z0-9]")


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


def _proportional_fallback(
    original_words: list[str], total_duration: float, start: float = 0.0, end: float | None = None
) -> list[WordTiming]:
    """Distribute original words evenly across [start, end], weighted by word length
    (longer words roughly take longer to say). Used for a span with no real ASR timing to
    anchor to - either the whole clip (no ASR words transcribed at all) or a short gap between
    two blocks of words that DID get real timing (see _align_words)."""
    end = total_duration if end is None else end
    weights = [max(len(w), 1) for w in original_words]
    total_weight = sum(weights) or 1
    span = max(end - start, 0.01)
    timings: list[WordTiming] = []
    t = start
    for word, weight in zip(original_words, weights):
        duration = span * (weight / total_weight)
        timings.append(WordTiming(word=word, start=t, end=t + duration))
        t += duration
    return timings


def _normalize(word: str) -> str:
    return _NORMALIZE_RE.sub("", word.lower())


def _align_words(original_words: list[str], asr_words: list[WordTiming], total_duration: float) -> list[WordTiming]:
    """Align `original_words` to `asr_words`' real timestamps via sequence matching, rather than
    an all-or-nothing exact-count check: the ASR transcription's word COUNT can differ from the
    script's even when the actual audio matches the script closely, e.g. a hyphenated script
    word like "Rabbit-Hole" gets transcribed by Whisper as two separate words "Rabbit"/"Hole".
    Requiring a perfect count match before trusting any real timing meant a single such
    tokenization mismatch anywhere in a long chunk discarded ALL real timing for the entire
    chunk, falling back to a crude character-length estimate with zero regard for actual pauses
    - barely noticeable for the main pipeline's few-sentence scenes, but very noticeable for
    audiobook's 300+ word chunks (confirmed 2026-08-12: a single such mismatch was silently
    wrecking sync for entire ~2-minute chunks).

    Matches the longest common subsequence of normalized words (case/punctuation-insensitive)
    between script and ASR output; matched words borrow the ASR's real timestamp for that
    position, and only the words that don't line up (typically a handful) get a local
    proportional estimate confined to the real-timed gap on either side of them - not the whole
    chunk.
    """
    orig_norm = [_normalize(w) for w in original_words]
    asr_norm = [_normalize(w.word) for w in asr_words]

    matcher = difflib.SequenceMatcher(a=orig_norm, b=asr_norm, autojunk=False)
    result: list[WordTiming | None] = [None] * len(original_words)
    for block in matcher.get_matching_blocks():
        for k in range(block.size):
            oi, ai = block.a + k, block.b + k
            result[oi] = WordTiming(word=original_words[oi], start=asr_words[ai].start, end=asr_words[ai].end)

    i = 0
    n = len(result)
    while i < n:
        if result[i] is not None:
            i += 1
            continue
        j = i
        while j < n and result[j] is None:
            j += 1
        left_end = result[i - 1].end if i > 0 else 0.0
        right_start = result[j].start if j < n else total_duration
        gap_words = original_words[i:j]
        for k, w in enumerate(_proportional_fallback(gap_words, total_duration, start=left_end, end=right_start)):
            result[i + k] = w
        i = j

    return [w for w in result if w is not None]  # every slot is always filled by the loop above


def align_scene_audio(audio_path: Path, narration_text: str, total_duration: float) -> list[WordTiming]:
    """Derive word-level timings for locally-generated narration audio.

    Most TTS engines don't return timestamps, so we transcribe the audio we just generated with
    a local Whisper model to recover word boundaries. The ASR transcription can mishear or
    re-tokenize a word here and there, so we NEVER use its transcribed text for captions - only
    its timing, matched back to the real script words via _align_words. If transcription
    returns nothing at all (e.g. near-silent audio), there's no real timing signal to anchor to
    and the whole clip falls back to a proportional estimate.
    """
    original_words = narration_text.split()
    asr_words = _transcribe_word_timings(audio_path)

    if not asr_words:
        return _proportional_fallback(original_words, total_duration)

    return _align_words(original_words, asr_words, total_duration)
