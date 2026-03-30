"""Application-wide configuration constants."""

from pathlib import Path

# ---------------------------------------------------------------------------
# Audio capture
# ---------------------------------------------------------------------------
SAMPLE_RATE = 16000
BLOCK_SIZE = 4000

# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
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

# ---------------------------------------------------------------------------
# Keywords (Vosk grammar)
# ---------------------------------------------------------------------------
START_KEYWORDS = ["start recording"]
STOP_KEYWORDS = ["stop recording"]
STRIP_PHRASES = START_KEYWORDS + STOP_KEYWORDS
WAKE_WORD_DEFAULT = "transcription"

# ---------------------------------------------------------------------------
# Streaming
# ---------------------------------------------------------------------------
CHUNK_DURATION = 3.0  # seconds per streaming chunk

# ---------------------------------------------------------------------------
# Window / visualizer
# ---------------------------------------------------------------------------
WIN_WIDTH = 300
CARD_H = 68
NUM_BARS = 5
BAR_W = 5
BAR_GAP = 7
BAR_MAX_H = 28
BAR_MIN_H = 6
