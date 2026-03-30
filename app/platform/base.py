"""Abstract base class for platform-specific integrations."""

from abc import ABC, abstractmethod

import numpy as np
import sounddevice as sd

from app.config import SAMPLE_RATE


class Platform(ABC):
    """Encapsulates everything that differs between macOS and Linux:
    clipboard, notifications, and the transcription backend.
    play_beep uses sounddevice which works everywhere.
    """

    @abstractmethod
    def copy_to_clipboard(self, text: str) -> None: ...

    @abstractmethod
    def notify(self, msg: str) -> None: ...

    @abstractmethod
    def load_model(self, model_size: str) -> None:
        """Load (or reload) the transcription model. Called from worker thread."""
        ...

    @abstractmethod
    def transcribe(self, audio: np.ndarray, language: str | None) -> str:
        """Transcribe float32 audio normalised to [-1, 1] at SAMPLE_RATE Hz.
        Returns empty string when audio is silent or no speech is detected.
        """
        ...

    def play_beep(self, freq: float = 800, dur: float = 0.08) -> None:
        t = np.linspace(0, dur, int(SAMPLE_RATE * dur), endpoint=False)
        fade = int(SAMPLE_RATE * 0.006)
        env = np.ones_like(t)
        env[:fade] = np.linspace(0, 1, fade)
        env[-fade:] = np.linspace(1, 0, fade)
        sd.play(
            (np.sin(2 * np.pi * freq * t) * env * 0.2 * 32767).astype(np.int16),
            SAMPLE_RATE,
        )
