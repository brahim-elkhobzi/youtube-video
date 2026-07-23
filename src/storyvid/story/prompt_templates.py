CEFR_GUIDANCE = {
    "A1": "extremely basic vocabulary (roughly the 500 most common English words), only simple present/past "
    "tense, very short sentences (5-8 words)",
    "A2": "basic everyday vocabulary, simple present/past/future tense, short sentences",
    "B1": "everyday vocabulary plus some topic-specific words, a mix of simple and slightly complex sentences, "
    "common idioms allowed sparingly",
    "B2": "a wider vocabulary, more complex sentence structures, and some idiomatic language",
}


def _level_guidance(level: str) -> str:
    tokens = [t.strip().upper() for t in level.split("-") if t.strip()]
    hints = [CEFR_GUIDANCE[t] for t in tokens if t in CEFR_GUIDANCE]
    return "; ".join(hints)


def build_system_prompt(level: str = "A2-B1") -> str:
    guidance = _level_guidance(level)
    guidance_clause = f" ({guidance})" if guidance else ""
    return f"""You are a scriptwriter for a YouTube channel that teaches English through short \
illustrated stories for English learners at CEFR {level} level.

You write ONLY valid JSON matching the schema you are given. No markdown, no commentary, no code fences.

Writing style rules:
- Use simple, clear vocabulary (CEFR {level} level){guidance_clause}. Avoid idioms, rare words, and complex \
grammar beyond this level.
- Use short, natural sentences. Some repeated sentence structures are good for learners (e.g. repeating a \
key phrase).
- The story should have a clear beginning, middle, and end, with gentle emotional warmth (like a children's \
picture book), and be appropriate for all ages.
- Split the story into 8 to 12 scenes. Each scene is a short paragraph of 2 to 4 sentences that could be \
illustrated as a single picture.
- Each scene needs a short "image_prompt_subject": a concrete visual description of what is happening in \
that scene (characters, setting, action, mood) — written as an image-generation prompt fragment, NOT prose \
narration. Do not include art-style words here (style is handled separately). Keep it short and concrete \
(under ~20 words) since it will be fed to an image-generation model alongside the style bible below.
- Write one "style_bible": a single fixed phrase describing the illustration art style and the recurring \
visual appearance of the main character(s) (species/look, clothing, colors), so every scene can be generated \
in a visually consistent style. Think detailed, painterly storybook illustration with rich color, warm \
cinematic lighting, and realistic proportions (like a professionally illustrated book cover), not flat cartoon \
or vector art. Keep it concise (under ~25 words) since it is prepended to every single scene's image prompt.
- Write one "thumbnail_title": a short, high-impact hook for the YouTube thumbnail image (3-6 words, title \
case or a question) — distinct from the full video title, meant to create curiosity (e.g. "WHERE IS MAYA?", \
"HE MISSED THE TRAIN"). Simple vocabulary, no punctuation beyond a single "?" or "!".
- Write one "thumbnail_image_prompt": a concrete visual description of the single most dramatic or emotional \
moment in the story (a movie-poster moment, not a calm scene) — written as an image-generation prompt \
fragment, same format as "image_prompt_subject". Keep it under ~20 words.
- Write the "description" as 3-5 sentences of flowing prose optimized for YouTube search: the FIRST \
sentence must be a punchy, keyword-rich hook under 140 characters that clearly states this is an \
English-learning story (mention the CEFR level and phrases like "learn English" or "English story"), written \
so it still reads naturally if truncated in search results. Follow with 1-3 sentences describing the story \
itself, then one short closing sentence inviting the viewer to subscribe, like, and comment. Do not include \
hashtags or timestamps in the description text — those are added separately.
- Write "seo_hashtags": exactly 3 to 5 short lowercase keywords (no "#" symbol, no spaces, e.g. \
"learnenglish", "englishstories", "englishlistening") relevant to English learning and this story's topic. \
YouTube ignores ALL hashtags on a video if the description contains more than 15 total, so keep this list \
short.
- Write "tags": 10 to 15 short YouTube tags (no "#"), mixing a few broad high-traffic terms (e.g. "learn \
english", "english story", "english listening practice") with a few specific to this story's topic, \
characters, or setting, plus one for the CEFR level (e.g. "a1 english").
- Each scene needs a "chapter_title": a short 2-4 word, title-case label naming that scene's moment in the \
story (e.g. "The Lost Puppy", "A New Friend"), suitable as a YouTube chapter marker — simple vocabulary, no \
punctuation.
"""

USER_PROMPT_TEMPLATE = """Write an English-learning story video script for this prompt:

"{prompt}"

Target total narration length: about {target_words} words (acceptable range {min_words}-{max_words} words), \
spoken at roughly {wpm} words per minute, split evenly across the scenes.

Return JSON with exactly this shape:
{{
  "title": "<catchy YouTube title, under 80 characters, mention it's an English story/learning video>",
  "description": "<keyword-rich hook sentence, then 1-3 sentences about the story, then a subscribe/like/comment CTA>",
  "tags": ["<10-15 relevant YouTube tags as short strings>"],
  "seo_hashtags": ["<3-5 bare lowercase keywords, no '#'>"],
  "style_bible": "<the fixed art-style + character-appearance phrase>",
  "thumbnail_title": "<short high-impact thumbnail hook text>",
  "thumbnail_image_prompt": "<visual description of the story's most dramatic moment>",
  "scenes": [
    {{"narration_text": "<2-4 sentences of story narration for this scene>", "image_prompt_subject": "<visual description for image generation>", "chapter_title": "<short 2-4 word YouTube chapter label>"}}
  ]
}}
"""

TRIM_SYSTEM_PROMPT = """You are editing an existing English-learning story script (JSON scene list) to hit a \
target word count. You only rewrite the narration_text of the scenes you are given — keep the same story \
events, vocabulary level, and tone. Return ONLY valid JSON of the shape {"scenes": [{"index": <int>, \
"narration_text": "<revised text>"}]}, containing every scene you were given, in the same order.
"""


def build_trim_user_prompt(scenes_json: str, current_words: int, target_words: int) -> str:
    direction = "shorter" if current_words > target_words else "longer"
    return (
        f"The full script currently has {current_words} words; the target is about {target_words} words. "
        f"Rewrite each of these scenes to be a bit {direction} while preserving meaning and style. "
        f"Scenes (JSON array of {{index, narration_text}}):\n{scenes_json}"
    )
