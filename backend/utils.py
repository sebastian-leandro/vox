"""Shared utility functions for transcribed text."""

import re
import unicodedata

from backend.consts import STRIP_PHRASES, WHISPER_HALLUCINATIONS


def normalise_text(text: str) -> str:
    """Lowercase, strip accents, keep only alphanumerics + spaces, collapse runs."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    no_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    cleaned = "".join(c if c.isalnum() else " " for c in no_accents)
    return " ".join(cleaned.split())


def clean_transcription(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"\[.*?\]", "", text)
    text = re.sub(r"\(.*?\)", "", text)
    for ph in STRIP_PHRASES:
        text = re.sub(re.escape(ph), "", text, flags=re.IGNORECASE)
    return " ".join(text.split()).strip()


def is_hallucination(text: str) -> bool:
    """True if the transcription is empty or a known Whisper silence hallucination.
    Used to discard phantom commands instead of acting on them."""
    norm = normalise_text(text)
    if not norm:
        return True
    return any(phrase in norm for phrase in WHISPER_HALLUCINATIONS)
