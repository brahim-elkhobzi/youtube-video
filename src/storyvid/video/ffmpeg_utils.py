from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


def check_ffmpeg_available() -> None:
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg was not found on PATH. Install ffmpeg and ensure it is on PATH.")
    if shutil.which("ffprobe") is None:
        raise RuntimeError("ffprobe was not found on PATH. Install ffmpeg (which includes ffprobe).")

    result = subprocess.run(["ffmpeg", "-filters"], capture_output=True, text=True, check=True)
    if "ass" not in result.stdout:
        raise RuntimeError(
            "This ffmpeg build does not appear to include the 'ass' filter (libass). "
            "Subtitle burn-in will fail. Install an ffmpeg build with --enable-libass."
        )


def ffprobe_duration_sec(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(result.stdout)
    return float(data["format"]["duration"])


def run_ffmpeg(args: list[str], description: str = "ffmpeg") -> None:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"{description} failed (exit {result.returncode}):\n{result.stderr}")
