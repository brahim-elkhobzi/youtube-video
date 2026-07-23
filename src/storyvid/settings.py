from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(PROJECT_ROOT / ".env"), extra="ignore")

    openrouter_api_key: str = ""
    openrouter_model: str = "anthropic/claude-sonnet-4.5"

    colab_server_url: str = ""
    kokoro_voice: str = "af_heart"
    whisper_align_model: str = "base"

    youtube_client_secrets_path: str = "config/client_secret.json"
    youtube_token_path: str = "config/token.json"
    default_privacy_status: str = "private"

    target_minutes_min: float = 3.0
    target_minutes_max: float = 5.0
    target_wpm: int = 170  # empirically Kokoro's actual speaking pace, not the ~140 wpm often cited for narration
    story_level: str = "A2-B1"  # default CEFR level; override per-run with `generate --level`

    video_width: int = 1920
    video_height: int = 1080
    video_fps: int = 30

    output_dir: str = "output"

    def resolved_path(self, relative: str) -> Path:
        p = Path(relative)
        return p if p.is_absolute() else PROJECT_ROOT / p


settings = Settings()
