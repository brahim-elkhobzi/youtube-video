from __future__ import annotations

from pathlib import Path

from storyvid.settings import settings
from storyvid.video.ffmpeg_utils import check_ffmpeg_available, run_ffmpeg

TARGET_ZOOM = 1.15
REEL_UPSCALE_W = 2160  # 2x settings.reel_video_width, mirroring video/kenburns.py's upscale ratio
REEL_UPSCALE_H = 3840
FADE_SEC = 1.5


def build_filter_complex(duration_sec: float) -> str:
    fps = settings.video_fps
    w, h = settings.reel_video_width, settings.reel_video_height
    frame_count = max(2, round(duration_sec * fps))

    zoom_increment = (TARGET_ZOOM - 1.0) / frame_count
    zoom_expr = f"min(1+{zoom_increment:.10f}*on,{TARGET_ZOOM})"
    x_expr = "iw/2-(iw/zoom/2)"
    y_expr = "ih/2-(ih/zoom/2)"
    fade_out_start = max(0.0, duration_sec - FADE_SEC)

    return (
        f"[0:v]scale={REEL_UPSCALE_W}:{REEL_UPSCALE_H}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={REEL_UPSCALE_W}:{REEL_UPSCALE_H},"
        f"zoompan=z='{zoom_expr}':x='{x_expr}':y='{y_expr}':d={frame_count}:s={w}x{h}:fps={fps}[vout];"
        f"[1:a]afade=t=in:st=0:d={FADE_SEC},afade=t=out:st={fade_out_start:.3f}:d={FADE_SEC}[aout]"
    )


def render_reel_clip(image_path: Path, music_path: Path, duration_sec: float, output_path: Path) -> None:
    """Render a single still frame as a slow-zoom vertical reel with looped/trimmed, faded music."""
    check_ffmpeg_available()
    filter_complex = build_filter_complex(duration_sec)

    run_ffmpeg(
        [
            "-loop",
            "1",
            "-i",
            str(image_path),
            "-stream_loop",
            "-1",
            "-i",
            str(music_path),
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-t",
            f"{duration_sec:.3f}",
            "-r",
            str(settings.video_fps),
            "-pix_fmt",
            "yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(output_path),
        ],
        description="Reel render",
    )
