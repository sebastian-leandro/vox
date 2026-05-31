"""TTS factory — builds the right backend based on settings + availability.

Resolution order:
1. Settings flag disabled → :class:`NullTTS` (no audio).
2. Piper voice present in cache → :class:`PiperTTS`.
3. Otherwise → :class:`NullTTS` with a warning printed once.
"""

from __future__ import annotations

from backend.tts.base import TTSService
from backend.tts.null import NullTTS


def get_tts_service(enabled: bool, voice: str) -> TTSService:
    """Return a TTSService. ``enabled=False`` always yields :class:`NullTTS`.

    If Piper is requested but the model is missing or piper-tts isn't
    installed, falls back to NullTTS rather than crashing — TTS is a UX nicety,
    not a correctness gate."""
    if not enabled:
        return NullTTS()
    try:
        from backend.tts.piper import PiperTTS
        return PiperTTS(voice_name=voice)
    except FileNotFoundError as e:
        print(f"[!] TTS desactivado: {e}")
        return NullTTS()
    except ImportError:
        print("[!] TTS desactivado: piper-tts no instalado (pip install piper-tts)")
        return NullTTS()
    except Exception as e:                # noqa: BLE001 (best-effort)
        print(f"[!] TTS desactivado por error: {e}")
        return NullTTS()
