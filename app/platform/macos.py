"""macOS platform — pbcopy, osascript, mlx-whisper (Metal + Neural Engine)."""

import subprocess

import numpy as np

from app.config import SAMPLE_RATE
from app.platform.base import Platform
from app.utils import clean_transcription

# Maps the generic model size names used in settings to MLX HuggingFace repos.
# mlx-community hosts quantised models optimised for Apple Silicon.
_MLX_REPOS: dict[str, str] = {
    "tiny":     "mlx-community/whisper-tiny-mlx",
    "base":     "mlx-community/whisper-base-mlx",
    "small":    "mlx-community/whisper-small-mlx",
    "medium":   "mlx-community/whisper-medium-mlx",
    "large-v2": "mlx-community/whisper-large-v2-mlx",
    "large-v3": "mlx-community/whisper-large-v3-mlx",
}


class MacOSPlatform(Platform):
    def __init__(self):
        self._repo: str | None = None

    # ------------------------------------------------------------------
    # Platform interface
    # ------------------------------------------------------------------
    def load_model(self, model_size: str) -> None:
        import mlx_whisper
        repo = _MLX_REPOS.get(model_size, _MLX_REPOS["medium"])
        print(f"[*] Loading MLX Whisper model: {repo}")
        # Warm-up transcription triggers Metal kernel compilation on first load.
        # Weights should already be cached (~/.cache/huggingface) from setup_mac.sh.
        mlx_whisper.transcribe(np.zeros(SAMPLE_RATE, dtype=np.float32), path_or_hf_repo=repo)
        self._repo = repo
        print(f"[*] MLX Whisper ready ({model_size})")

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
