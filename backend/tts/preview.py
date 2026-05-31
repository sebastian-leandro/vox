"""One-shot voice preview for the settings UI.

Plays a short sample with a chosen Piper voice WITHOUT touching the saved
config — drives the settings dialog's "test voice" button. Runs on a daemon
thread so the GUI never blocks on synthesis (the first use of a voice may
download it). Best-effort: a missing voice / piper falls back to silence.
"""

from __future__ import annotations

import threading

import sounddevice as sd

from backend.tts.factory import get_tts_service

# Short, neutral sample keyed by the voice's language prefix (es_… / en_…).
_SAMPLES: dict[str, str] = {
    "es": "Hola, soy tu asistente de voz.",
    "en": "Hi, I'm your voice assistant.",
}
_lock = threading.Lock()


def _lang_of(voice_id: str) -> str:
    return voice_id.split("_", 1)[0].lower() if voice_id else "es"


def preview_voice(voice_id: str) -> None:
    """Synthesize + play a sample with ``voice_id`` on a background thread.
    Serialized so a second click cuts the first preview instead of overlapping."""
    def _run() -> None:
        with _lock:
            try:
                sd.stop()  # cut any previous preview still playing
                tts = get_tts_service(enabled=True, voice=voice_id)
                sample = _SAMPLES.get(_lang_of(voice_id), _SAMPLES["en"])
                pcm = tts.synthesise(sample)
                if pcm is not None and pcm.size:
                    sd.play(pcm, samplerate=tts.sample_rate, blocking=True)
            except Exception as e:  # noqa: BLE001 — preview is a nicety, never fatal
                print(f"[!] Voice preview failed: {e}")

    threading.Thread(target=_run, daemon=True, name="vox-voice-preview").start()
