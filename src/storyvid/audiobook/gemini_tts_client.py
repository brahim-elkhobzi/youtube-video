from __future__ import annotations

import wave
from io import BytesIO

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from storyvid.settings import settings

STYLE_INSTRUCTION = "Read aloud in a warm, clear, steady narrator voice, at a measured pace"

_client: genai.Client | None = None


class GeminiTTSUnavailable(Exception):
    """Raised when the Gemini API key is missing."""


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        if not settings.gemini_api_key:
            raise GeminiTTSUnavailable("GEMINI_API_KEY is not set in .env")
        _client = genai.Client(api_key=settings.gemini_api_key)
    return _client


def _is_retriable(exc: BaseException) -> bool:
    # Server-side (5xx) errors and explicit rate limiting (429) are worth retrying; anything
    # else (bad API key, invalid voice name, malformed request) is a permanent failure that
    # would just waste time retrying the same broken call.
    if isinstance(exc, genai_errors.ServerError):
        return True
    if isinstance(exc, genai_errors.ClientError):
        return getattr(exc, "code", None) == 429
    return False


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=2, min=2, max=20),
    retry=retry_if_exception(_is_retriable),
    reraise=True,
)
def _generate_pcm(client: genai.Client, text: str, voice: str) -> bytes:
    response = client.models.generate_content(
        model=settings.gemini_tts_model,
        contents=f"{STYLE_INSTRUCTION}: {text}",
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice))
            ),
        ),
    )
    return response.candidates[0].content.parts[0].inline_data.data


def _pcm_to_wav_bytes(pcm: bytes, channels: int = 1, rate: int = 24000, sample_width: int = 2) -> bytes:
    buf = BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sample_width)
        wf.setframerate(rate)
        wf.writeframes(pcm)
    return buf.getvalue()


def synthesize_wav_bytes(text: str, voice: str | None = None) -> bytes:
    """Synthesize `text` via Gemini's dedicated TTS model, returning WAV bytes.

    Mirrors tts/colab_client.py:synthesize_wav_bytes's (text-in, WAV-bytes-out) contract so
    audiobook/tts_stage.py's per-chunk loop reads the same as tts/stage.py's. No `speed`
    parameter (unlike colab_client's) - Gemini's TTS models expose no numeric rate knob the way
    Kokoro does.
    """
    client = _get_client()
    pcm = _generate_pcm(client, text, voice or settings.gemini_tts_voice)
    return _pcm_to_wav_bytes(pcm)
