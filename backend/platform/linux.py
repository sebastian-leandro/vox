"""Linux platform — wl-copy, notify-send, faster-whisper (CUDA or CPU).

Capabilities (volume/brightness/screenshot) are composed in from
``backend.platform.capabilities.linux``."""

import subprocess
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

from backend.consts import OSNames
from backend.platform.base import Platform
from backend.platform.capabilities import (
    BrightnessCapability,
    ScreenshotCapability,
    VolumeCapability,
)
from backend.platform.capabilities.linux import (
    LinuxBrightness,
    LinuxScreenshot,
    LinuxVolume,
)
from backend.utils import clean_transcription


class LinuxPlatform(Platform):
    os_name = OSNames.LINUX

    def __init__(self):
        self.os_name = OSNames.LINUX
        self._device, self._compute = self._detect_device()
        self._model: WhisperModel | None = None
        # Capabilities — one instance per platform; lifetime = process.
        self._volume = LinuxVolume()
        self._brightness = LinuxBrightness()
        self._screenshot = LinuxScreenshot()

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
    # Device detection
    # ------------------------------------------------------------------
    def _detect_device(self) -> tuple[str, str]:
        try:
            import ctranslate2
            cuda_types = ctranslate2.get_supported_compute_types("cuda")
            if cuda_types:
                print(f"[*] CUDA available (compute types: {cuda_types})")
                return "cuda", "float16"
        except Exception:
            pass
        print("[*] Using CPU (int8)")
        return "cpu", "int8"

    # ------------------------------------------------------------------
    # Platform interface
    # ------------------------------------------------------------------
    def load_model(self, model_size: str) -> None:
        print(f"[*] Loading faster-whisper {model_size} ({self._device}/{self._compute})...")
        self._model = WhisperModel(
            model_size, device=self._device, compute_type=self._compute,
        )
        print(f"[*] faster-whisper {model_size} ready")

    def transcribe(self, audio: np.ndarray, language: str | None) -> str:
        if self._model is None:
            return ""
        segs, _ = self._model.transcribe(
            audio,
            language=language,
            vad_filter=True,             # drop silence/noise → far fewer hallucinations
            no_speech_threshold=0.6,     # stricter no-speech gate
            log_prob_threshold=-1.0,
            condition_on_previous_text=False,
        )
        return clean_transcription(" ".join(s.text.strip() for s in segs))

    def copy_to_clipboard(self, text: str) -> None:
        try:
            subprocess.run(["wl-copy", "--", text], check=False, timeout=5)
        except FileNotFoundError:
            print("[!] wl-copy not found — install wl-clipboard")

    def notify(self, msg: str) -> None:
        try:
            subprocess.Popen(
                ["notify-send", "-a", "Vox", "Vox", msg],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except FileNotFoundError:
            pass

    def system_info(self) -> str:
        import platform as _plat
        return (f"Sistema operativo: Linux ({self._distro()})\n"
                f"Kernel: {_plat.release()}\n"
                f"Arquitectura: {_plat.machine()}")

    @staticmethod
    def _distro() -> str:
        try:
            for line in Path("/etc/os-release").read_text().splitlines():
                if line.startswith("PRETTY_NAME="):
                    return line.split("=", 1)[1].strip().strip('"')
        except OSError:
            pass
        return "desconocida"
