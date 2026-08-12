from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(PROJECT_ROOT / ".env"), extra="ignore")

    openrouter_api_key: str = ""
    openrouter_model: str = "anthropic/claude-sonnet-4.5"

    colab_server_url: str = ""
    kokoro_voice: str = "af_heart"
    kokoro_speed: float = 1.0  # override per-run with `generate --speed`; e.g. 0.85 for slower, clearer narration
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

    reel_video_width: int = 1080
    reel_video_height: int = 1920
    reel_duration_sec: float = 18.0

    shadowing_video_width: int = 1920  # landscape long-form, matching the main pipeline (not reel's vertical)
    shadowing_video_height: int = 1080
    shadowing_video_fps: int = 30
    shadowing_caption_emphasis_scale: float = 1.4  # last word of each caption line is rendered this much bigger
    shadowing_whisper_model: str = "small"  # bigger than whisper_align_model's "base" - transcript text accuracy matters here, not just timing
    shadowing_clip_pad_before_sec: float = 1.0
    shadowing_clip_pad_after_sec: float = 1.0
    shadowing_titlecard_duration_sec: float = 2.5
    shadowing_source_cache_dir: str = "sources/pd_films"  # shared across runs, not per-run under output/
    shadowing_num_phrases: int = 5
    shadowing_clips_per_phrase: int = 3
    shadowing_min_phrases: int = 3  # refuse to assemble a video with fewer usable phrase segments than this
    shadowing_min_matches_per_phrase: int = 2  # a segment needs at least this many clips to "count" as usable

    shadow_scene_window_sec: float = 300.0  # 5 minutes
    shadow_scene_edge_buffer_sec: float = 180.0  # skip this much at the start/end when picking a window (credits)
    shadow_scene_speeds: list[float] = [0.75, 0.75, 1.0]  # one speed per repeat, in playback order
    shadow_scene_max_phrases: int = 60  # cap so a mis-segmented transcript can't blow up render time/video length

    shadow_repeat_num_phrases: int = 5  # phrases picked from anywhere in the film (not one window)
    shadow_repeat_speeds: list[float] = [0.75, 0.75, 1.0]  # one speed per repeat, in playback order

    gemini_api_key: str = ""
    gemini_tts_model: str = "gemini-2.5-flash-preview-tts"
    gemini_tts_voice: str = "Kore"

    audiobook_chunk_target_words: int = 350  # ~2.1 min at target_wpm, well under Gemini TTS's quality-drift threshold
    audiobook_chunk_max_words: int = 500  # hard cap; a single overlong sentence may still exceed this rather than being split mid-sentence
    audiobook_video_width: int = 1920
    audiobook_video_height: int = 1080
    audiobook_video_fps: int = 30
    audiobook_source_cache_dir: str = "sources/pd_books"  # shared across runs, not per-run under output/

    output_dir: str = "output"

    def resolved_path(self, relative: str) -> Path:
        p = Path(relative)
        return p if p.is_absolute() else PROJECT_ROOT / p


settings = Settings()
