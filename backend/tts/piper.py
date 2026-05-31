"""PiperTTS — local on-device TTS via Rhasspy's Piper (ONNX runtime).

Model files (``<voice>.onnx`` + ``<voice>.onnx.json``) live under
``~/.cache/vox/tts/`` by default. The voice is loaded once at construction
and reused for every ``synthesise`` call — no per-sentence model reload.

Sample rate comes from the model's JSON config (typically 22050 Hz for the
``-high`` voices). We expose it via ``sample_rate`` so the SpeechQueue knows
what to feed sounddevice.

API: ``PiperVoice.synthesize(text)`` returns an iterable of ``AudioChunk``s
(one per sentence) with raw int16 numpy arrays — no WAV header overhead.
We concatenate all chunks for the given input so the SpeechQueue gets a
single buffer per call to schedule into sounddevice.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from backend.tts.base import TTSService

_DEFAULT_CACHE = Path.home() / ".cache" / "vox" / "tts"

# 1.0 = velocidad nominal de la voz. <1.0 acorta cada fonema (suena más rápido)
# sin time-stretching artificial. 0.90 ≈ 4% más rápido manteniendo prosodia
# natural; 0.85 empezaba a atropellarse, 0.80 suena urgente.
_DEFAULT_LENGTH_SCALE = 0.90


class PiperTTS(TTSService):
    def __init__(self, voice_name: str, cache_dir: Path | None = None,
                 length_scale: float = _DEFAULT_LENGTH_SCALE):
        cache = cache_dir or _DEFAULT_CACHE
        model_path = cache / f"{voice_name}.onnx"
        config_path = cache / f"{voice_name}.onnx.json"
        if not model_path.exists() or not config_path.exists():
            raise FileNotFoundError(
                f"Piper model {voice_name} no encontrado en {cache}. "
                f"Esperado: {model_path.name} + {config_path.name}"
            )
        # Lazy imports: piper is optional — if not installed, the factory swaps
        # in NullTTS. SynthesisConfig lets us tune length_scale per request.
        from piper import PiperVoice
        from piper.config import SynthesisConfig
        self._voice = PiperVoice.load(str(model_path), config_path=str(config_path))
        self._syn_config = SynthesisConfig(length_scale=length_scale)
        self.sample_rate = int(self._voice.config.sample_rate)

    def synthesise(self, text: str) -> np.ndarray:
        """Return int16 mono PCM for ``text``. The Piper API gives us one
        :class:`AudioChunk` per sentence inside the input; we concatenate them
        because the SpeechQueue is already splitting on punctuation upstream,
        so in practice this loop runs once per call."""
        chunks: list[np.ndarray] = []
        for chunk in self._voice.synthesize(text, syn_config=self._syn_config):
            arr = chunk.audio_int16_array
            if arr is not None and arr.size > 0:
                chunks.append(arr)
        if not chunks:
            return np.zeros(0, dtype=np.int16)
        return np.concatenate(chunks) if len(chunks) > 1 else chunks[0]
