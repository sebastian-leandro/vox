"""Voice keywords — Vosk grammar tokens and wake words."""

# ---------------------------------------------------------------------------
# Dictation flow
# ---------------------------------------------------------------------------
START_KEYWORDS = ["start recording"]
STOP_KEYWORDS = ["stop recording"]
STRIP_PHRASES = START_KEYWORDS + STOP_KEYWORDS

# Wake word that shows the window and arms dictation.
WAKE_WORD_DEFAULT = "transcription"

# ---------------------------------------------------------------------------
# Command flow
# ---------------------------------------------------------------------------
# Default wake word that arms command mode: the next utterance is interpreted
# as an action (e.g. "open firefox") instead of being dictated to the
# clipboard. Persisted in settings as ``command_wake_word``; this is the
# fallback if the settings file has no value yet (first run).
COMMAND_WAKE_WORD_DEFAULT = "friday"
