from __future__ import annotations

import json

from rich.console import Console

from storyvid.audiobook.gemini_tts_client import synthesize_wav_bytes
from storyvid.audiobook.models import AudiobookPlan, BookChunk
from storyvid.audiobook.run_context import AudiobookContext
from storyvid.tts.alignment import align_scene_audio
from storyvid.video.ffmpeg_utils import ffprobe_duration_sec

console = Console()


def synthesize_chunk(chunk: BookChunk, ctx: AudiobookContext, voice: str) -> None:
    audio_path = ctx.chunk_audio_path(chunk.index)
    audio_bytes = synthesize_wav_bytes(chunk.text, voice=voice)

    # Atomic write - a killed process must never leave a corrupt-but-existing file at the exact
    # path the idempotency check below looks for.
    tmp_path = audio_path.with_name(audio_path.name + ".part")
    tmp_path.write_bytes(audio_bytes)
    tmp_path.replace(audio_path)

    duration = ffprobe_duration_sec(audio_path)
    word_timings = align_scene_audio(audio_path, chunk.text, duration)

    alignment_path = ctx.chunk_alignment_path(chunk.index)
    alignment_path.write_text(json.dumps([w.model_dump() for w in word_timings], indent=2), encoding="utf-8")

    chunk.audio_path = str(audio_path)
    chunk.word_timings = word_timings
    chunk.duration_sec = duration
    chunk.audio_status = "done"


def run_chunk_tts_stage(plan: AudiobookPlan, ctx: AudiobookContext, force: bool = False) -> list[int]:
    failed: list[int] = []
    for chunk in plan.chunks:
        audio_path = ctx.chunk_audio_path(chunk.index)
        if not force and chunk.audio_status == "done" and audio_path.exists():
            continue
        console.print(f"Chunk {chunk.index + 1}/{len(plan.chunks)}: synthesizing narration ({chunk.word_count} words)...")
        try:
            synthesize_chunk(chunk, ctx, voice=plan.voice)
        except Exception as e:
            console.print(f"[red]Chunk {chunk.index + 1} TTS failed: {e}[/red]")
            chunk.audio_status = "failed"
            failed.append(chunk.index)
        # Saved inside the loop, after every single chunk - a killed multi-chunk run must only
        # lose the in-flight chunk, not everything back to a single end-of-loop save (unlike
        # tts/stage.py's run_tts_stage, which saves once after the whole loop - fine there since
        # a handful of short scenes finish in well under a minute).
        ctx.save_plan(plan)
    return failed
