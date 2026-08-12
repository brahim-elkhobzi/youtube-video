from __future__ import annotations

import re
from dataclasses import dataclass

START_RE = re.compile(r"\*\*\*\s*START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*\*\*", re.IGNORECASE | re.DOTALL)
END_RE = re.compile(r"\*\*\*\s*END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK.*?\*\*\*", re.IGNORECASE | re.DOTALL)

_ILLUSTRATION_RE = re.compile(r"\[Illustration[^\]]*\]", re.IGNORECASE)

_CHAPTER_HEADING_RE = re.compile(
    r"^(chapter|part|book)\s+"
    r"([ivxlcdm]+|\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|"
    r"fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)\b\.?$",
    re.IGNORECASE,
)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def strip_gutenberg_boilerplate(raw_text: str) -> str:
    """Cut Gutenberg's standard license/header boilerplate, keeping only the book's own text.

    Fails loudly if either marker is missing rather than silently narrating license text - a
    missing marker means this release doesn't match the expected format and needs a human look,
    not a best-effort guess.
    """
    start_match = START_RE.search(raw_text)
    end_match = END_RE.search(raw_text)
    if not start_match or not end_match or end_match.start() <= start_match.end():
        raise RuntimeError(
            "Could not find Project Gutenberg's START/END markers in this book's text - "
            "refusing to narrate unknown content. This release may be formatted differently "
            "than expected and needs a manual look."
        )
    body = raw_text[start_match.end() : end_match.start()]
    body = _ILLUSTRATION_RE.sub("", body)
    return body.strip("\n")


@dataclass
class Chapter:
    index: int  # 1-indexed, by detection order (not necessarily the book's own numbering)
    title: str
    body: str  # raw paragraph text, not yet chunked for TTS


def split_into_chapters(text: str) -> list[Chapter]:
    """Split boilerplate-stripped book text into chapters, detected via heading paragraphs like
    "CHAPTER I", "Chapter 3", "Part Two". Text before the first detected heading (front matter,
    table of contents) is discarded - only real chapters are selectable. The heading paragraph
    itself is kept as the first line of its chapter's body, since it's real book content a
    listener expects to hear announced, not just a label.

    Loose heuristic by design: most Gutenberg fiction uses one of a handful of predictable
    heading conventions, and a miss is immediately visible via `--list-chapters` rather than
    silently producing a bad video.
    """
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]

    chapters: list[Chapter] = []
    current_title: str | None = None
    current_paragraphs: list[str] = []

    def flush() -> None:
        if current_title is not None and current_paragraphs:
            chapters.append(Chapter(index=len(chapters) + 1, title=current_title, body="\n\n".join(current_paragraphs)))

    for para in paragraphs:
        collapsed = " ".join(para.split())
        if len(collapsed.split()) <= 6 and _CHAPTER_HEADING_RE.match(collapsed):
            flush()
            current_title = collapsed
            current_paragraphs = [collapsed]
            continue
        if current_title is not None:
            current_paragraphs.append(para)
    flush()

    return chapters


@dataclass
class RawChunk:
    text: str
    word_count: int


def _finalize_chunk(sentences: list[str]) -> RawChunk:
    text = " ".join(sentences)
    return RawChunk(text=text, word_count=len(text.split()))


def chunk_chapter_text(body: str, target_words: int, max_words: int) -> list[RawChunk]:
    """Greedily pack one chapter's body into TTS-call-sized chunks, never splitting a sentence
    across two chunks (a single overlong sentence is allowed to exceed max_words rather than
    being cut). Paragraph/sentence splitting here is intentionally naive (misses some
    abbreviations like "Mr.") - safe specifically because a bad split only shifts a chunk
    boundary, never drops or duplicates text.
    """
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", body) if p.strip()]
    sentences: list[str] = []
    for para in paragraphs:
        sentences.extend(s.strip() for s in _SENTENCE_SPLIT_RE.split(para) if s.strip())

    chunks: list[RawChunk] = []
    current: list[str] = []
    current_words = 0
    for sentence in sentences:
        n = len(sentence.split())
        if current and current_words + n > max_words:
            chunks.append(_finalize_chunk(current))
            current, current_words = [], 0
        current.append(sentence)
        current_words += n
        if current_words >= target_words:
            chunks.append(_finalize_chunk(current))
            current, current_words = [], 0

    if current:
        chunks.append(_finalize_chunk(current))

    return chunks
