from __future__ import annotations

import json
from pathlib import Path

import requests
from faster_whisper import WhisperModel
from rich.console import Console

from storyvid.models import WordTiming
from storyvid.settings import settings
from storyvid.shadowing.models import PublicDomainFilm
from storyvid.video.ffmpeg_utils import run_ffmpeg

console = Console()

ARCHIVE_METADATA_URL = "https://archive.org/metadata/{archive_id}"
ARCHIVE_DOWNLOAD_URL = "https://archive.org/download/{archive_id}/{filename}"
VIDEO_EXTENSIONS = (".mp4", ".mkv", ".avi", ".mov", ".ogv", ".webm")

_whisper_model: WhisperModel | None = None


class ArchiveOrgUnreachable(Exception):
    """Raised when an archive.org item's metadata or video file can't be fetched."""


class _CacheEntry:
    """Owns one film's cache directory: source.<ext>, transcript.json, cache_meta.json.

    `cache_meta.json` is the source of truth for whether the download/transcript are actually
    complete - never inferred from bare file existence, so a crashed/interrupted download or
    transcription doesn't get silently treated as done on a later run.
    """

    def __init__(self, film: PublicDomainFilm):
        self.film = film
        self.root = settings.resolved_path(settings.shadowing_source_cache_dir) / film.archive_id
        self.root.mkdir(parents=True, exist_ok=True)

    @property
    def meta_path(self) -> Path:
        return self.root / "cache_meta.json"

    @property
    def transcript_path(self) -> Path:
        return self.root / "transcript.json"

    def video_path_for(self, ext: str) -> Path:
        return self.root / f"source{ext}"

    def load_meta(self) -> dict:
        if self.meta_path.exists():
            return json.loads(self.meta_path.read_text(encoding="utf-8"))
        return {"download_status": "pending", "transcript_status": "pending"}

    def save_meta(self, meta: dict) -> None:
        tmp = self.meta_path.with_name(self.meta_path.name + ".part")
        tmp.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        tmp.replace(self.meta_path)

    def downloaded_video_path(self) -> Path | None:
        meta = self.load_meta()
        ext = meta.get("video_ext")
        if meta.get("download_status") == "done" and ext:
            p = self.video_path_for(ext)
            if p.exists():
                return p
        return None


def _pick_video_file(files: list[dict]) -> dict | None:
    candidates = [f for f in files if Path(f.get("name", "")).suffix.lower() in VIDEO_EXTENSIONS]
    if not candidates:
        return None
    mp4s = [f for f in candidates if Path(f["name"]).suffix.lower() == ".mp4"]
    pool = mp4s or candidates  # prefer mp4 (most broadly ffmpeg-friendly), else fall back to any video derivative

    def size_of(f: dict) -> int:
        try:
            return int(f.get("size", 0))
        except (TypeError, ValueError):
            return 0

    return max(pool, key=size_of)


def ensure_film_downloaded(film: PublicDomainFilm) -> Path:
    """Download (once, cached forever after) the best available video derivative for `film`."""
    entry = _CacheEntry(film)
    cached = entry.downloaded_video_path()
    if cached is not None:
        return cached

    console.print(f"[dim]{film.title} ({film.year}): fetching archive.org metadata...[/dim]")
    metadata_url = ARCHIVE_METADATA_URL.format(archive_id=film.archive_id)
    try:
        resp = requests.get(metadata_url, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as e:
        raise ArchiveOrgUnreachable(f"Could not fetch metadata for '{film.archive_id}': {e}") from e

    video_file = _pick_video_file(data.get("files", []))
    if video_file is None:
        raise ArchiveOrgUnreachable(f"No usable video derivative found for '{film.archive_id}'")

    filename = video_file["name"]
    ext = Path(filename).suffix
    final_path = entry.video_path_for(ext)
    tmp_path = final_path.with_name(final_path.name + ".part")

    console.print(f"{film.title} ({film.year}): downloading '{filename}'...")
    download_url = ARCHIVE_DOWNLOAD_URL.format(archive_id=film.archive_id, filename=filename)
    try:
        with requests.get(download_url, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(tmp_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=1024 * 1024):
                    f.write(chunk)
    except requests.RequestException as e:
        tmp_path.unlink(missing_ok=True)
        raise ArchiveOrgUnreachable(f"Download failed for '{film.archive_id}': {e}") from e

    tmp_path.replace(final_path)  # only becomes source.<ext> once fully written - protects resume from partial files

    meta = entry.load_meta()
    meta["download_status"] = "done"
    meta["video_ext"] = ext
    entry.save_meta(meta)
    return final_path


def _get_shadowing_whisper_model() -> WhisperModel:
    global _whisper_model
    if _whisper_model is None:
        _whisper_model = WhisperModel(settings.shadowing_whisper_model, device="cpu", compute_type="int8")
    return _whisper_model


def ensure_film_transcribed(film: PublicDomainFilm, video_path: Path) -> Path:
    """Transcribe (once, cached forever after) the full film's audio with word-level timings.

    Unlike tts/alignment.py's use of Whisper (timing only, script text is always trusted over
    ASR), there is no ground-truth script here - the transcribed text IS the only signal for
    whether a phrase exists in this film, run against much noisier archival audio than clean
    TTS output. So this intentionally uses a bigger, dedicated model
    (settings.shadowing_whisper_model) rather than settings.whisper_align_model.
    """
    entry = _CacheEntry(film)
    meta = entry.load_meta()
    if (
        meta.get("transcript_status") == "done"
        and meta.get("whisper_model") == settings.shadowing_whisper_model
        and entry.transcript_path.exists()
    ):
        return entry.transcript_path

    console.print(
        f"[yellow]{film.title} ({film.year}): transcribing full film audio with faster-whisper "
        f"('{settings.shadowing_whisper_model}') - first time only, this can take 10-30+ minutes "
        f"on CPU.[/yellow]"
    )

    audio_path = entry.root / "audio.wav"
    run_ffmpeg(
        ["-i", str(video_path), "-vn", "-ac", "1", "-ar", "16000", str(audio_path)],
        description=f"audio extraction for {film.archive_id}",
    )

    model = _get_shadowing_whisper_model()
    segments, _ = model.transcribe(str(audio_path), word_timestamps=True, vad_filter=True)
    timings: list[WordTiming] = []
    for segment in segments:
        for w in segment.words or []:
            timings.append(WordTiming(word=w.word.strip(), start=w.start, end=w.end))
    audio_path.unlink(missing_ok=True)

    tmp_path = entry.transcript_path.with_name(entry.transcript_path.name + ".part")
    tmp_path.write_text(json.dumps([w.model_dump() for w in timings], indent=2), encoding="utf-8")
    tmp_path.replace(entry.transcript_path)

    meta["transcript_status"] = "done"
    meta["whisper_model"] = settings.shadowing_whisper_model
    entry.save_meta(meta)
    return entry.transcript_path


def load_transcript(film: PublicDomainFilm) -> list[WordTiming]:
    entry = _CacheEntry(film)
    data = json.loads(entry.transcript_path.read_text(encoding="utf-8"))
    return [WordTiming(**d) for d in data]
