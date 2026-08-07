from __future__ import annotations

from storyvid.story.openrouter_client import chat_json, parse_json_defensive

SYSTEM_PROMPT = (
    "You are writing a one-line usage note for an English-learning video aimed at A2-B1 "
    "learners. Given a short phrase or line of movie dialogue, explain in VERY FEW words "
    "(8-12 words max) when or how someone would actually use this expression in real life. "
    "Be concrete and simple - not a dictionary definition, a practical 'use this when...' note. "
    "Do not repeat the phrase itself. Respond as JSON: {\"usage_note\": \"...\"}"
)


def explain_phrase(phrase: str) -> str:
    """One short, practical usage note for a phrase, via the same OpenRouter integration the
    main story pipeline uses. Best-effort: callers should treat failures as non-fatal (the
    stress/rhythm card is still useful without this note)."""
    raw = chat_json(SYSTEM_PROMPT, f"Phrase: {phrase!r}")
    data = parse_json_defensive(raw)
    note = str(data.get("usage_note", "")).strip()
    if not note:
        raise RuntimeError("LLM returned an empty usage_note")
    return note
