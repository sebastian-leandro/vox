"""Discover Piper TTS voices for the SettingsWindow selector.

Two sources merged:
  1. Voices already cached locally — ``~/.cache/vox/tts/*.onnx`` filenames
     (without the extension) are the canonical voice IDs Piper accepts.
  2. A curated suggestion list — popular ES/EN voices the user can type in
     and Piper will auto-download on first use. Lets newcomers discover
     options without browsing GitHub.

We don't pre-download anything here; that's Piper's job at first synthesise.
"""

from __future__ import annotations

from pathlib import Path


# Where Piper downloads voices (matches ``backend.tts.piper``'s cache dir).
_VOICE_CACHE_DIR = Path.home() / ".cache" / "vox" / "tts"


# Curated Piper voices, ordered by language → quality. Each entry is the
# exact Piper voice name (matches the filename Piper looks up). The display
# label is built on the fly by the UI ("ES · María (high)").
#
# Picked from rhasspy/piper-voices v1.0.0 — only "high" / "medium" tiers.
_SUGGESTED: tuple[str, ...] = (
    # Spanish
    "es_ES-davefx-medium",
    "es_ES-sharvard-medium",
    "es_MX-claude-high",
    "es_MX-ald-medium",
    # English (UK)
    "en_GB-cori-high",
    "en_GB-northern_english_male-medium",
    "en_GB-alan-medium",
    # English (US)
    "en_US-amy-medium",
    "en_US-ryan-high",
    "en_US-lessac-high",
)


def list_voices() -> tuple[str, ...]:
    """Return Piper voice IDs available to pick from.

    The result is a deduplicated, ordered tuple: cached voices first
    (already downloaded, immediately usable), then suggested voices the
    user might want to try. Empty input directory + missing suggestions
    is theoretically possible, but :data:`_SUGGESTED` is hardcoded so the
    list is never empty in practice."""
    seen: set[str] = set()
    out: list[str] = []
    if _VOICE_CACHE_DIR.exists():
        for onnx in sorted(_VOICE_CACHE_DIR.glob("*.onnx")):
            name = onnx.stem
            if name not in seen:
                seen.add(name)
                out.append(name)
    for sug in _SUGGESTED:
        if sug not in seen:
            seen.add(sug)
            out.append(sug)
    return tuple(out)


def display_label(voice_id: str) -> str:
    """Build a human-readable label for the selector.

    ``en_GB-cori-high`` → ``"en-GB · cori (high)"``. Falls back to the raw ID
    if it doesn't follow the Piper convention."""
    try:
        lang_region, rest = voice_id.split("-", 1)
        voice, quality = rest.rsplit("-", 1)
        lang_pretty = lang_region.replace("_", "-")
        return f"{lang_pretty} · {voice} ({quality})"
    except ValueError:
        return voice_id
