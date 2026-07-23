from __future__ import annotations

from pathlib import Path

from storyvid.settings import settings
from storyvid.video.ffmpeg_utils import run_ffmpeg

LEAD_PAD_SEC = 0.3
TRAIL_PAD_SEC = 0.3
TARGET_ZOOM = 1.15
UPSCALE_W = 3840
UPSCALE_H = 2160


def build_filter_complex(audio_duration_sec: float, scene_index: int) -> tuple[str, float, int]:
    """Build the ffmpeg filter_complex string for one scene's Ken Burns clip.

    Returns (filter_complex, total_duration_sec, frame_count).
    """
    fps = settings.video_fps
    w, h = settings.video_width, settings.video_height
    total_duration = audio_duration_sec + LEAD_PAD_SEC + TRAIL_PAD_SEC
    frame_count = max(2, round(total_duration * fps))

    zoom_increment = (TARGET_ZOOM - 1.0) / frame_count
    # Alternate pan direction per scene for visual variety.
    direction = 1 if scene_index % 2 == 0 else -1

    zoom_expr = f"min(1+{zoom_increment:.10f}*on,{TARGET_ZOOM})"
    x_expr = f"iw/2-(iw/zoom/2)+({direction})*((iw-iw/zoom)/2)*(on/{frame_count})"
    y_expr = "ih/2-(ih/zoom/2)"

    lead_ms = int(LEAD_PAD_SEC * 1000)

    filter_complex = (
        f"[0:v]scale={UPSCALE_W}:{UPSCALE_H}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={UPSCALE_W}:{UPSCALE_H},"
        f"zoompan=z='{zoom_expr}':x='{x_expr}':y='{y_expr}':d={frame_count}:s={w}x{h}:fps={fps}[vout];"
        f"[1:a]adelay={lead_ms}|{lead_ms},apad=pad_dur={TRAIL_PAD_SEC}[aout]"
    )
    return filter_complex, total_duration, frame_count


def render_scene_clip(
    image_path: Path,
    audio_path: Path,
    audio_duration_sec: float,
    scene_index: int,
    output_path: Path,
) -> float:
    """Render one scene as a Ken Burns pan/zoom clip with its narration muxed in.

    Returns the clip's total duration in seconds (audio duration + lead/trail padding).
    """
    fps = settings.video_fps
    filter_complex, total_duration, frame_count = build_filter_complex(audio_duration_sec, scene_index)

    run_ffmpeg(
        [
            "-loop",
            "1",
            "-i",
            str(image_path),
            "-i",
            str(audio_path),
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-t",
            f"{total_duration:.3f}",
            "-r",
            str(fps),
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
        description=f"Ken Burns render for scene {scene_index}",
    )

    return total_duration
