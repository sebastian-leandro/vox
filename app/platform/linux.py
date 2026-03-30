"""Linux platform — wl-copy, notify-send, faster-whisper (CUDA or CPU)."""

import subprocess

import numpy as np
from faster_whisper import WhisperModel

from app.config import SAMPLE_RATE
from app.platform.base import Platform
from app.utils import clean_transcription


class LinuxPlatform(Platform):
    def __init__(self):
        self._device, self._compute = self._detect_device()
        self._model: WhisperModel | None = None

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
        use_vad = len(audio) / SAMPLE_RATE > 5.0
        segs, _ = self._model.transcribe(
            audio,
            language=language,
            vad_filter=use_vad,
            no_speech_threshold=0.3,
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
