"""Shared utility functions."""

import re

from app.config import STRIP_PHRASES


def clean_transcription(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"\[.*?\]", "", text)
    text = re.sub(r"\(.*?\)", "", text)
    for ph in STRIP_PHRASES:
        text = re.sub(re.escape(ph), "", text, flags=re.IGNORECASE)
    return " ".join(text.split()).strip()
