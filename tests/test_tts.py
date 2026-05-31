"""TTS layer — sentence splitter, queue behaviour, cancel-all.

We don't touch real Piper or sounddevice here; a FakeTTS records what gets
synthesised and a monkeypatched ``sd.play`` records what would have been
played. That keeps these tests offline + deterministic.
"""

from __future__ import annotations

import threading
import time

import numpy as np

from backend.tts.base import SpeechQueue, TTSService, iter_sentences
from backend.tts.null import NullTTS


# ---------------------------------------------------------------- sentence split
def test_split_simple_period():
    assert list(iter_sentences("Hola mundo. Cómo estás?")) == ["Hola mundo.", "Cómo estás?"]


def test_split_keeps_punctuation_attached():
    assert list(iter_sentences("Listo, abrí Firefox.")) == ["Listo,", "abrí Firefox."]


def test_split_skips_whitespace_chunks():
    assert list(iter_sentences("Uno.  Dos.   ")) == ["Uno.", "Dos."]


def test_split_long_sentence_no_split():
    """A clause without punctuation comes through as one chunk."""
    text = "Encontré doscientos archivos en tu carpeta personal"
    assert list(iter_sentences(text)) == [text]


def test_split_empty_text_yields_nothing():
    assert list(iter_sentences("")) == []
    assert list(iter_sentences("   ")) == []


# ---------------------------------------------------------------- FakeTTS + queue
class _FakeTTS(TTSService):
    """Records sentences synthesised; returns a tiny PCM buffer so the queue
    proceeds (sounddevice is patched at call site)."""
    sample_rate = 22050

    def __init__(self):
        self.spoken: list[str] = []
        self.lock = threading.Lock()

    def synthesise(self, text: str) -> np.ndarray:
        with self.lock:
            self.spoken.append(text)
        return np.zeros(8, dtype=np.int16)


def _patch_sd_play(monkeypatch):
    """Make sd.play a no-op so the test doesn't open the audio device."""
    import sounddevice as sd
    monkeypatch.setattr(sd, "play", lambda *a, **k: None)
    monkeypatch.setattr(sd, "stop", lambda *a, **k: None)


def test_speech_queue_plays_each_sentence(monkeypatch):
    _patch_sd_play(monkeypatch)
    tts = _FakeTTS()
    q = SpeechQueue(tts)
    try:
        q.say("Listo. Abrí Firefox. Te aviso si necesito algo.")
        # Wait until worker has drained (bounded)
        for _ in range(50):
            if len(tts.spoken) >= 3:
                break
            time.sleep(0.02)
        assert tts.spoken == ["Listo.", "Abrí Firefox.", "Te aviso si necesito algo."]
    finally:
        q.shutdown()


def test_speech_queue_cancel_all_drops_pending(monkeypatch):
    """After cancel_all() the queue is empty; subsequent say() still works."""
    _patch_sd_play(monkeypatch)
    tts = _FakeTTS()
    q = SpeechQueue(tts)
    try:
        # Block the worker on a slow synthesis so cancel can race in.
        slow = threading.Event()
        original_synth = tts.synthesise
        def synth(text):
            slow.wait(timeout=2.0)
            return original_synth(text)
        tts.synthesise = synth                       # type: ignore[assignment]
        q.say("Uno. Dos. Tres.")
        q.cancel_all()
        slow.set()
        time.sleep(0.1)
        # Worker may have started "Uno." before cancel; what matters is that
        # not all three sentences were spoken — the rest were dropped.
        assert len(tts.spoken) < 3
    finally:
        q.shutdown()


def test_speech_queue_handles_null_tts(monkeypatch):
    """NullTTS returns 0-byte PCM; the queue should not crash."""
    _patch_sd_play(monkeypatch)
    q = SpeechQueue(NullTTS())
    try:
        q.say("Esto no debería sonar pero tampoco romper.")
        time.sleep(0.05)
    finally:
        q.shutdown()


def test_speech_queue_skips_empty_text(monkeypatch):
    _patch_sd_play(monkeypatch)
    tts = _FakeTTS()
    q = SpeechQueue(tts)
    try:
        q.say("")
        q.say("   ")
        time.sleep(0.05)
        assert tts.spoken == []
    finally:
        q.shutdown()
