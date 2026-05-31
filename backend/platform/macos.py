"""macOS platform — pbcopy, osascript, mlx-whisper (Metal + Neural Engine).

Capabilities (volume/brightness/screenshot) are composed in from
``backend.platform.capabilities.macos``."""

import subprocess

import numpy as np

from backend.platform.base import Platform
from backend.platform.capabilities import (
    BrightnessCapability,
    ScreenshotCapability,
    VolumeCapability,
)
from backend.platform.capabilities.macos import (
    MacOSBrightness,
    MacOSScreenshot,
    MacOSVolume,
)
from backend.utils import clean_transcription

from backend.consts import SAMPLE_RATE, OSNames, MLX_REPOS

class MacOSPlatform(Platform):
    os_name = OSNames.DARWIN

    def __init__(self):
        self._repo: str | None = None
        # Capabilities — one instance per platform; lifetime = process.
        self._volume = MacOSVolume()
        self._brightness = MacOSBrightness()
        self._screenshot = MacOSScreenshot()

    # ------------------------------------------------------------------
    # Capabilities (composed)
    # ------------------------------------------------------------------
    @property
    def volume(self) -> VolumeCapability:
        return self._volume

    @property
    def brightness(self) -> BrightnessCapability:
        return self._brightness

    @property
    def screenshot(self) -> ScreenshotCapability:
        return self._screenshot

    # ------------------------------------------------------------------
    # Platform interface
    # ------------------------------------------------------------------
    def load_model(self, model_size: str) -> None:
        import mlx_whisper
        repo = MLX_REPOS.get(model_size, MLX_REPOS["medium"])
        print(f"[*] Loading MLX Whisper model: {repo}")

        mlx_whisper.transcribe(np.zeros(SAMPLE_RATE, dtype=np.float32), path_or_hf_repo=repo)
        self._repo = repo
        print(f"[*] MLX Wchisper ready ({model_size})")

    def transcribe(self, audio: np.ndarray, language: str | None) -> str:
        if self._repo is None:
            return ""
        import mlx_whisper
        kwargs: dict = {}
        if language:
            kwargs["language"] = language
        result = mlx_whisper.transcribe(audio, path_or_hf_repo=self._repo, **kwargs)
        raw = result.get("text", "") if isinstance(result, dict) else str(result)
        return clean_transcription(raw.strip())

    def copy_to_clipboard(self, text: str) -> None:
        try:
            subprocess.run(["pbcopy"], input=text.encode(), check=False, timeout=5)
        except FileNotFoundError:
            print("[!] pbcopy not found")

    def notify(self, msg: str) -> None:
        # Escape double-quotes so osascript doesn't break on punctuation.
        safe = msg.replace('"', '\\"')
        try:
            subprocess.Popen(
                ["osascript", "-e",
                 f'display notification "{safe}" with title "Vox"'],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except FileNotFoundError:
            pass

    def system_info(self) -> str:
        import platform as _plat
        version = _plat.mac_ver()[0] or "desconocida"
        return (f"Sistema operativo: macOS {version}\n" f"Arquitectura: {_plat.machine()}")
