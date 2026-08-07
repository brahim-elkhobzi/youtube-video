from __future__ import annotations

import re

# Standard ESL "sentence stress" teaching rule: content words (nouns, main verbs, adjectives,
# adverbs) carry stress; function words (articles, prepositions, plain pronouns, conjunctions,
# plain auxiliary/modal verbs) are unstressed and compress in natural speech - this is what
# gives English its stress-timed rhythm ("the TEACHER gave the STUDENT a BOOK"). Not phonetic
# syllable-level stress (no dictionary/NLP library in this project for that) - a lightweight,
# well-established heuristic for a supplementary teaching aid, not a linguistically exhaustive
# analyzer. Negation ("not"/"n't") is deliberately excluded from this list and always treated as
# stressed below, since negation reverses meaning and is commonly emphasized in speech.
_FUNCTION_WORDS = {
    "a", "an", "the",
    "i", "you", "he", "she", "it", "we", "they", "me", "him", "her", "us", "them",
    "my", "your", "his", "its", "our", "their", "mine", "yours", "hers", "ours", "theirs",
    "this", "that", "these", "those", "who", "whom", "which", "whose",
    "in", "on", "at", "by", "for", "with", "about", "against", "between", "into", "through",
    "during", "before", "after", "above", "below", "to", "from", "up", "down", "of", "off",
    "over", "under", "again", "further", "out", "as",
    "and", "but", "or", "nor", "so", "yet", "although", "because", "since", "unless", "while", "if",
    "am", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did",
    "will", "would", "shall", "should", "may", "might", "must", "can", "could",
    "there",
}


def _normalize(word: str) -> str:
    return re.sub(r"[^a-z']", "", word.lower())


def mark_stress(words: list[str]) -> list[bool]:
    """Return, per word, whether it should read as stressed (True) or unstressed (False)."""
    stressed = []
    for word in words:
        norm = _normalize(word)
        if not norm:
            stressed.append(False)
            continue
        if norm == "not" or norm.endswith("n't"):
            stressed.append(True)
        else:
            stressed.append(norm not in _FUNCTION_WORDS)
    return stressed


def rhythm_pattern(stressed: list[bool]) -> str:
    """A simple da/DA rhythm line, e.g. [False, True, False] -> 'da DA da'."""
    return " ".join("DA" if s else "da" for s in stressed)
