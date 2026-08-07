from __future__ import annotations

import json
from pathlib import Path

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
from rich.console import Console
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from storyvid.models import StoryPlan
from storyvid.run_context import RunContext
from storyvid.settings import settings
from storyvid.youtube.auth import get_credentials
from storyvid.youtube.description_builder import build_final_description

console = Console()

CATEGORY_ID_EDUCATION = "27"
CHUNK_SIZE = 4 * 1024 * 1024
RETRIABLE_STATUS_CODES = {500, 502, 503, 504}


def _is_retriable(exc: BaseException) -> bool:
    if isinstance(exc, HttpError):
        return exc.resp.status in RETRIABLE_STATUS_CODES
    return isinstance(exc, (ConnectionError, TimeoutError))


@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=2, min=2, max=30),
    retry=retry_if_exception(_is_retriable),
    reraise=True,
)
def _next_chunk_with_retry(request):
    return request.next_chunk()


def upload_video_raw(
    title: str,
    description: str,
    tags: list[str],
    video_path: Path,
    privacy_status: str | None = None,
) -> dict:
    """Core resumable-upload call, independent of StoryPlan - used directly by content types
    that don't have a StoryPlan (e.g. shadowing/youtube_meta.py), and by upload_video() below
    for the main pipeline.
    """
    creds = get_credentials()
    youtube = build("youtube", "v3", credentials=creds)

    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": tags,
            "categoryId": CATEGORY_ID_EDUCATION,
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": {
            "privacyStatus": privacy_status or settings.default_privacy_status,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(video_path), chunksize=CHUNK_SIZE, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    console.print(f"Uploading '{title}' to YouTube ({body['status']['privacyStatus']})...")
    response = None
    while response is None:
        status, response = _next_chunk_with_retry(request)
        if status:
            console.print(f"  upload progress: {int(status.progress() * 100)}%")

    video_id = response["id"]
    console.print(f"[bold green]Uploaded:[/bold green] https://youtu.be/{video_id}")

    return {"video_id": video_id, "url": f"https://youtu.be/{video_id}", "response": response}


def upload_video(
    plan: StoryPlan,
    video_path: Path,
    privacy_status: str | None = None,
) -> dict:
    return upload_video_raw(plan.title, build_final_description(plan), plan.tags, video_path, privacy_status)


def delete_video(video_id: str) -> None:
    """Permanently delete a video from YouTube. Irreversible - unlike setting privacyStatus to
    private, there is no undo. Callers should confirm with the user before calling this."""
    creds = get_credentials()
    youtube = build("youtube", "v3", credentials=creds)
    youtube.videos().delete(id=video_id).execute()
    console.print(f"[bold red]Deleted:[/bold red] https://youtu.be/{video_id}")


def set_thumbnail(video_id: str, thumbnail_path: Path) -> bool:
    """Upload a custom thumbnail for an already-uploaded video. Returns True on success.

    Non-fatal on failure (e.g. the channel isn't phone-verified for custom thumbnails) -
    the video itself is already live either way, so callers should warn and continue.
    """
    try:
        creds = get_credentials()
        youtube = build("youtube", "v3", credentials=creds)
        youtube.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(thumbnail_path))).execute()
        console.print("[bold green]Custom thumbnail set.[/bold green]")
        return True
    except HttpError as e:
        console.print(
            f"[yellow]Could not set custom thumbnail (video uploaded fine regardless): {e}. "
            f"Custom thumbnails require your YouTube channel to be phone-verified: "
            f"https://www.youtube.com/verify[/yellow]"
        )
        return False


def run_upload_stage(
    plan: StoryPlan, ctx: RunContext, privacy_status: str | None = None, force: bool = False
) -> dict:
    if ctx.upload_result_path.exists() and not force:
        console.print("[dim]Video already uploaded for this run, skipping (use --force-upload).[/dim]")
        result = json.loads(ctx.upload_result_path.read_text(encoding="utf-8"))
    else:
        result = upload_video(plan, ctx.final_video_path, privacy_status)
        ctx.upload_result_path.write_text(
            json.dumps({"video_id": result["video_id"], "url": result["url"]}, indent=2), encoding="utf-8"
        )

    if ctx.thumbnail_path.exists():
        set_thumbnail(result["video_id"], ctx.thumbnail_path)

    return result
