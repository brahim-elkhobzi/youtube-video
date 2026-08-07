from __future__ import annotations

import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from storyvid.colab_common import ColabServerUnreachable, require_colab_url
from storyvid.settings import settings

REQUEST_TIMEOUT_SEC = 120


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=2, min=2, max=20),
    retry=retry_if_exception_type((requests.ConnectionError, requests.Timeout)),
    reraise=True,
)
def synthesize_wav_bytes(text: str, voice: str | None = None, speed: float | None = None) -> bytes:
    base_url = require_colab_url()

    try:
        response = requests.post(
            f"{base_url}/tts",
            json={
                "text": text,
                "voice": voice or settings.kokoro_voice,
                "speed": speed if speed is not None else settings.kokoro_speed,
            },
            timeout=REQUEST_TIMEOUT_SEC,
        )
    except requests.ConnectionError as e:
        raise ColabServerUnreachable(
            f"Could not reach Colab server at {base_url}. Is the notebook still running and is "
            f"COLAB_SERVER_URL up to date (ngrok URLs change each time the notebook restarts)?"
        ) from e

    response.raise_for_status()
    return response.content
