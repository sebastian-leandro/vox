"""Model paths, sizes and language options."""

from pathlib import Path

__all__ = [
    "DATA_DIR", "VOSK_MODEL_PATH", "WHISPER_MODEL_SIZE", "LANGUAGE",
    "WHISPER_MODELS", "LANGUAGES",
]

DATA_DIR = Path.home() / ".local" / "share" / "vox"
VOSK_MODEL_PATH = DATA_DIR / "vosk-model-small-en-us-0.15"
WHISPER_MODEL_SIZE = "medium"

# Whisper language — "en" for English, "es" for Spanish, None for auto-detect.
# Explicit language is more reliable on short audio clips.
LANGUAGE = "es"

# Available options for the settings UI
WHISPER_MODELS = ["tiny", "base", "small", "medium", "large-v2", "large-v3"]
LANGUAGES = [
    (None, "Auto-detect"),
    ("en", "English"),
    ("es", "Español"),
    ("pt", "Português"),
    ("fr", "Français"),
    ("de", "Deutsch"),
    ("it", "Italiano"),
    ("ja", "日本語"),
    ("zh", "中文"),
    ("ko", "한국어"),
    ("ru", "Русский"),
    ("ar", "العربية"),
    ("hi", "हिन्दी"),
    ("nl", "Nederlands"),
    ("pl", "Polski"),
    ("sv", "Svenska"),
    ("tr", "Türkçe"),
    ("uk", "Українська"),
]
