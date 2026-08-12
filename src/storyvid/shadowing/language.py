from __future__ import annotations

import re

from langdetect import DetectorFactory, LangDetectException, detect_langs

DetectorFactory.seed = 0  # deterministic results run-to-run, rather than langdetect's default RNG

# langdetect is unreliable on very short text (1-2 words) - it misclassifies common English
# words/interjections ("Yes.", "No.", "Hi.", "Go.", "Wow.") as other languages with high
# confidence, which would wrongly reject exactly the kind of short, natural phrases a shadowing
# tool should keep. For phrases this short, skip the detector entirely if every word is a
# well-known common English word/interjection - empirically validated against real examples,
# including the ambiguous case of "No." (valid as both an English and a Spanish word - erring
# toward keeping it is the right tradeoff, since it's far more useful as English content than
# costly if a rare Spanish "No." slips through).
_COMMON_SHORT_ENGLISH_WORDS = {
    "yes", "no", "ok", "okay", "alright", "hi", "hey", "hello", "bye", "goodbye",
    "wow", "why", "what", "who", "when", "where", "how", "go", "stop", "come",
    "wait", "look", "watch", "help", "please", "thanks", "thank", "sorry", "sure",
    "right", "oh", "ah", "um", "well", "now", "here", "there", "out", "in", "up", "down",
    "on", "off", "not", "never", "always", "maybe", "really", "great", "good", "bad",
    "fine", "yeah", "yep", "nope", "huh", "hmm",
}

# Below this confidence, langdetect's top guess is unreliable noise (see "Oh, I know, I know."
# misclassified as Polish at 0.57 during testing) - give the phrase the benefit of the doubt
# rather than reject genuinely English content over a coin-flip-confidence wrong guess.
_CONFIDENCE_THRESHOLD = 0.7


def is_english(text: str) -> bool:
    """Best-effort check that `text` reads as English - used to filter out phrases that happen
    to be in another language (e.g. Spanish-language scenes in an otherwise English film)
    before they get selected as English-teaching phrases. Permissive by design: only rejects
    when there's a real, confident signal of a different language, never on mere uncertainty.
    """
    words = [re.sub(r"[^a-zA-Z]", "", w).lower() for w in text.split()]
    words = [w for w in words if w]
    if words and len(words) <= 2 and all(w in _COMMON_SHORT_ENGLISH_WORDS for w in words):
        return True

    try:
        langs = detect_langs(text)
    except LangDetectException:
        return True  # not enough signal to classify at all - don't punish short phrases
    if not langs:
        return True

    top = langs[0]
    return top.lang == "en" or top.prob < _CONFIDENCE_THRESHOLD
