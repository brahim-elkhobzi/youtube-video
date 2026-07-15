from __future__ import annotations

from storyvid.settings import settings


class ColabServerUnreachable(Exception):
    """Raised when the Colab notebook's ngrok URL is missing or unreachable."""


def require_colab_url() -> str:
    if not settings.colab_server_url:
        raise ColabServerUnreachable(
            "COLAB_SERVER_URL is not set in .env - start the Colab notebook "
            "(colab/kokoro_tts_server.ipynb) and paste the ngrok URL it prints into .env "
            "as COLAB_SERVER_URL."
        )
    return settings.colab_server_url.rstrip("/")
