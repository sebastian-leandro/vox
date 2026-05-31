"""NullTTS — no-op backend.

Used when TTS is disabled in settings or when Piper isn't installed. The
SpeechQueue can be wired against it safely; ``synthesise`` returns an empty
buffer so the worker just does nothing."""

from __future__ import annotations

import numpy as np

from backend.tts.base import TTSService


class NullTTS(TTSService):
    sample_rate = 22050

    def synthesise(self, text: str) -> np.ndarray:    # noqa: ARG002
        return np.zeros(0, dtype=np.int16)
