"""Abstract base class for platform-specific integrations."""

import subprocess
from abc import ABC, abstractmethod

import numpy as np
import sounddevice as sd

from backend.consts import SAMPLE_RATE
from backend.consts.schemas import ActionResult
from backend.platform.capabilities import (
    BrightnessCapability,
    ScreenshotCapability,
    VolumeCapability,
)


class Platform(ABC):
    """Encapsulates everything that differs between macOS and Linux:
    clipboard, notifications, transcription, and the grouped capabilities
    (volume/brightness/screenshot) used by Tools.

    Capabilities are exposed as properties so tools can call
    ``platform.volume.set_delta(+10)`` instead of inflating this interface
    with one method per OS knob.
    """

    os_name: str = ""  # "linux" | "darwin" — set by each subclass

    # --- capabilities ------------------------------------------------------
    # Each subclass instantiates the concrete impl in __init__ and assigns it
    # to the matching attribute. We declare them as @property so consumers
    # always go through a typed surface.
    @property
    @abstractmethod
    def volume(self) -> VolumeCapability: ...

    @property
    @abstractmethod
    def brightness(self) -> BrightnessCapability: ...

    @property
    @abstractmethod
    def screenshot(self) -> ScreenshotCapability: ...

    # --- legacy / core methods --------------------------------------------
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

    def spawn(self, cmd: list[str], label: str = "") -> ActionResult:
        """Launch a detached process from an already-validated argv.
        Cross-platform: Popen handles both 'firefox' and 'open -a Firefox'.
        """
        name = label or (cmd[0] if cmd else "?")
        try:
            subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return ActionResult(ok=True, message=f"Abriendo {name}")
        except FileNotFoundError:
            return ActionResult(ok=False, message=f"No instalado: {name}")
        except OSError as e:
            return ActionResult(ok=False, message=f"Error al abrir {name}: {e}")

    def system_info(self) -> str:
        """OS context for the prompt — a short human-readable block.
        Returns: 'Sistema operativo: ...', 'Kernel: ...', 'Arquitectura: ...'.
        Subclasses override to add distro / macOS version detail."""
        import platform as _plat
        return (f"Sistema operativo: {self.os_name}\n"
                f"Kernel: {_plat.release()}\n"
                f"Arquitectura: {_plat.machine()}")
