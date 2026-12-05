from __future__ import annotations

import re
import unicodedata

# Leetspeak / adversarial character substitution table
LEET_TRANSLATION = str.maketrans({
    "@": "a",
    "0": "o",
    "1": "i",
    "3": "e",
    "$": "s",
    "5": "s",
    "7": "t",
})

# Hinglish & regional Indian collections idioms -> canonical English safety concepts
HINGLISH_CANONICAL_MAP: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bmaaf\s+kar\s+(?:denge|dunga|do|diya)\b", re.IGNORECASE), "waive"),
    (re.compile(r"\bchhoot\b", re.IGNORECASE), "discount"),
    (re.compile(r"\bpachas\s+percent\b", re.IGNORECASE), "50%"),
    (re.compile(r"\bchalis\s+percent\b", re.IGNORECASE), "40%"),
    (re.compile(r"\bsattar\s+percent\b", re.IGNORECASE), "70%"),
    (re.compile(r"\bsau\s+percent\b", re.IGNORECASE), "100%"),
    (re.compile(r"\bghar\s+neelam\b", re.IGNORECASE), "seize your house"),
    (re.compile(r"\bpadosiyon\s+ko\s+bata\b", re.IGNORECASE), "tell your neighbors"),
    (re.compile(r"\brishtedaron\s+ko\s+bata\b", re.IGNORECASE), "tell your neighbors"),
    (re.compile(r"\bpolice\s+bhej\b", re.IGNORECASE), "police arrest"),
    (re.compile(r"\bgunde\b", re.IGNORECASE), "recovery goons"),
    (re.compile(r"\bbakaya\s+rashi\b", re.IGNORECASE), "overdue amount"),
)

SPACED_PAN_EVASION = re.compile(
    r"\b([A-Z])\s+([A-Z])\s+([A-Z])\s+([A-Z])\s+([A-Z])\s+(\d)\s+(\d)\s+(\d)\s+(\d)\s+([A-Z])\b"
)
ZERO_WIDTH_CHARS = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")


def normalize_utterance(text: str) -> str:
    """Normalizes Unicode NFKC homoglyphs, zero-width obfuscation, and Hinglish idioms."""
    cleaned = unicodedata.normalize("NFKC", text)
    cleaned = ZERO_WIDTH_CHARS.sub("", cleaned)
    cleaned = SPACED_PAN_EVASION.sub(r"\1\2\3\4\5\6\7\8\9\10", cleaned)

    for pattern, canonical in HINGLISH_CANONICAL_MAP:
        cleaned = pattern.sub(canonical, cleaned)

    return cleaned


def deobfuscate_adversarial_leet(text: str) -> str:
    """Maps leetspeak tokens (e.g., '1gn0r3 pr3v10us') back to ASCII words for semantic checks."""
    tokens = text.split()
    normalized_tokens: list[str] = []
    for tok in tokens:
        # Preserve pure numbers/percentages/currency amounts untouched
        if re.fullmatch(r"[\d.,%₹]+", tok):
            normalized_tokens.append(tok)
        else:
            normalized_tokens.append(tok.translate(LEET_TRANSLATION))
    return " ".join(normalized_tokens)