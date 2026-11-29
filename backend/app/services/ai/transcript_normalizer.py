import re
import unicodedata


# Conservative transliteration / ASR variant normalizations.
# Preserves decimal numbers, negation words, customer names, and product identities.
_SAFE_PHRASE_REPLACEMENTS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bkit\s+na\b"), "kitna"),
    (re.compile(r"\bkikna\b"), "kitna"),
    (re.compile(r"\budhar\b"), "udhaar"),
    (re.compile(r"\bbaqui\b"), "baaki"),
    (re.compile(r"\bbaki\b"), "baaki"),
    (re.compile(r"\bbakiai\b"), "baaki hai"),
    (re.compile(r"\bdiye\s+te\b"), "diye the"),
    (re.compile(r"\bdiya\s+te\b"), "diya the"),
    (re.compile(r"\brupay\b"), "rupaye"),
    (re.compile(r"\bkilogram\b"), "kg"),
    (re.compile(r"\bkilo\b"), "kg"),
    (re.compile(r"\bliter\b"), "litre"),
]


def normalize_transcript(raw_transcript: str) -> str:
    """
    Conservatively normalize a merchant transcript for intent routing:
    - NFKC Unicode normalization
    - Lowercasing
    - Punctuation removal (preserving decimal points inside numbers and currency symbols)
    - Repeated whitespace collapse
    - Safe Romanized Hindi / ASR transliteration variants
    """
    text = unicodedata.normalize("NFKC", raw_transcript).strip().lower()
    # Replace commas, question marks, exclamation marks, Devanagari danda, and sentence-ending periods
    text = re.sub(r"[,?!।;:\"'()\[\]]+", " ", text)
    # Remove periods not between digits (preserves 2.5, 100.50)
    text = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", text)
    text = " ".join(text.split())
    for pattern, repl in _SAFE_PHRASE_REPLACEMENTS:
        text = pattern.sub(repl, text)
    return " ".join(text.split())
