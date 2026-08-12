from __future__ import annotations

import json
from pathlib import Path

import requests
from rich.console import Console

from storyvid.audiobook.models import PublicDomainBook
from storyvid.settings import settings

console = Console()

GUTENBERG_TEXT_URL = "https://www.gutenberg.org/cache/epub/{gutenberg_id}/pg{gutenberg_id}.txt"


class GutenbergUnreachable(Exception):
    """Raised when a Gutenberg book's plain-text file can't be fetched."""


def _cache_dir(book: PublicDomainBook) -> Path:
    d = settings.resolved_path(settings.audiobook_source_cache_dir)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _text_path(book: PublicDomainBook) -> Path:
    return _cache_dir(book) / f"{book.gutenberg_id}.txt"


def _illustration_path(book: PublicDomainBook) -> Path:
    assert book.illustration_url is not None
    suffix = Path(book.illustration_url).suffix or ".jpg"
    return _cache_dir(book) / f"{book.gutenberg_id}_illustration{suffix}"


def _meta_path(book: PublicDomainBook) -> Path:
    return _cache_dir(book) / f"{book.gutenberg_id}.meta.json"


def _load_meta(book: PublicDomainBook) -> dict:
    p = _meta_path(book)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"download_status": "pending"}


def _save_meta(book: PublicDomainBook, meta: dict) -> None:
    p = _meta_path(book)
    tmp = p.with_name(p.name + ".part")
    tmp.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    tmp.replace(p)


def ensure_book_text_downloaded(book: PublicDomainBook) -> Path:
    """Download (once, cached forever after) `book`'s plain-text file from Project Gutenberg."""
    meta = _load_meta(book)
    text_path = _text_path(book)
    if meta.get("download_status") == "done" and text_path.exists():
        return text_path

    url = GUTENBERG_TEXT_URL.format(gutenberg_id=book.gutenberg_id)
    console.print(f"[dim]{book.title}: fetching text from {url}...[/dim]")
    try:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as e:
        raise GutenbergUnreachable(f"Could not fetch text for '{book.title}' (id {book.gutenberg_id}): {e}") from e

    try:
        text = resp.content.decode("utf-8")
    except UnicodeDecodeError:
        console.print(
            f"[yellow]{book.title}: text is not valid UTF-8 (older Gutenberg release) - "
            f"decoding with replacement characters for any bad bytes.[/yellow]"
        )
        text = resp.content.decode("utf-8", errors="replace")

    tmp_path = text_path.with_name(text_path.name + ".part")
    tmp_path.write_text(text, encoding="utf-8")
    tmp_path.replace(text_path)

    meta["download_status"] = "done"
    _save_meta(book, meta)
    return text_path


def ensure_illustration_downloaded(book: PublicDomainBook) -> Path | None:
    """Download (once, cached forever after) `book`'s real illustration from Gutenberg's own
    edition, if one is configured (book_library.py's `illustration_url`). Returns None if this
    title has no confirmed illustration - callers fall back to a plain generated card."""
    if not book.illustration_url:
        return None

    illustration_path = _illustration_path(book)
    meta = _load_meta(book)
    if meta.get("illustration_status") == "done" and illustration_path.exists():
        return illustration_path

    console.print(f"[dim]{book.title}: fetching illustration from {book.illustration_url}...[/dim]")
    try:
        resp = requests.get(book.illustration_url, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as e:
        raise GutenbergUnreachable(f"Could not fetch illustration for '{book.title}': {e}") from e

    tmp_path = illustration_path.with_name(illustration_path.name + ".part")
    tmp_path.write_bytes(resp.content)
    tmp_path.replace(illustration_path)

    meta["illustration_status"] = "done"
    _save_meta(book, meta)
    return illustration_path
