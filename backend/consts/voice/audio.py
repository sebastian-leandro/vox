"""Audio capture and streaming constants."""

# ---------------------------------------------------------------------------
# Capture
# ---------------------------------------------------------------------------
SAMPLE_RATE = 16000
BLOCK_SIZE = 4000  # 0.25 s per callback block at SAMPLE_RATE

# ---------------------------------------------------------------------------
# Dictation streaming
# ---------------------------------------------------------------------------
CHUNK_DURATION = 3.0  # seconds per streaming transcription chunk

# ---------------------------------------------------------------------------
# Command capture (post wake word) — simple end-of-speech VAD
# ---------------------------------------------------------------------------
COMMAND_MAX_DURATION = 8.0      # hard cap on a single spoken command (s)
COMMAND_INITIAL_TIMEOUT = 3.0   # cancel capture if no speech starts within this (s)
COMMAND_SILENCE_DURATION = 0.8  # trailing silence that ends the capture (s)
COMMAND_SILENCE_RMS = 0.012     # block RMS (normalised) below this counts as silence

# ---------------------------------------------------------------------------
# Transcription filtering
# ---------------------------------------------------------------------------
# Phrases Whisper hallucinates on silence/noise (trained on YouTube subtitles).
# Stored normalised (lowercase, no accents/punctuation); matched as substrings.
WHISPER_HALLUCINATIONS: frozenset[str] = frozenset({
    "gracias por ver el video",
    "gracias por ver",
    "suscribete al canal",
    "subtitulos realizados por la comunidad de amara org",
    "subtitulos por",
    "thanks for watching",
    "thank you for watching",
})
