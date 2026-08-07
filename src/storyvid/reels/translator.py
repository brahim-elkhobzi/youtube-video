from __future__ import annotations

from storyvid.reels.models import SourceQuote
from storyvid.story.openrouter_client import chat_json, parse_json_defensive

SYSTEM_PROMPT = """You are a literary translator and illustrator's assistant working with real, \
public-domain quotes from Fyodor Dostoevsky's novels.

You write ONLY valid JSON matching the schema you are given. No markdown, no commentary, no code fences.

Rules:
- Translate the given English quote into Arabic LITERALLY and FAITHFULLY. Do not paraphrase, do \
not add words, do not invent imagery or meaning that is not in the source text. This is a real \
quote from a real author - accuracy matters more than eloquence.
- Write a short "attribution_arabic": the author's name in Arabic ("فيودور دوستويفسكي") followed \
by the given book title (already provided to you - copy it exactly) and location.
- Write an "image_prompt": a concrete visual description (in English, for an image-generation \
model) of a single dramatic, moody, cinematic scene that captures the feeling of this quote - \
19th-century Russian literary atmosphere, painterly and atmospheric, NOT a literal illustration \
of the words themselves. Keep it under 25 words.
"""

USER_PROMPT_TEMPLATE = """Quote (English, from {book_title_en}, {location}):
"{english_text}"

Book title in Arabic (use exactly as given, do not translate yourself): {book_title_ar}

Return JSON with exactly this shape:
{{
  "quote_arabic": "<literal, faithful Arabic translation of the quote>",
  "attribution_arabic": "<author name in Arabic + the book title above + location>",
  "image_prompt": "<dramatic, cinematic scene description in English>"
}}
"""


def translate_quote(quote: SourceQuote) -> dict:
    user_prompt = USER_PROMPT_TEMPLATE.format(
        book_title_en=quote.book_title_en,
        location=quote.location,
        english_text=quote.english_text,
        book_title_ar=quote.book_title_ar,
    )
    raw = chat_json(SYSTEM_PROMPT, user_prompt)
    data = parse_json_defensive(raw)
    return {
        "quote_arabic": data["quote_arabic"].strip(),
        "attribution_arabic": data["attribution_arabic"].strip(),
        "image_prompt": data["image_prompt"].strip(),
    }
