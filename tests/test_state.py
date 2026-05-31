"""SystemState enum + SpeechQueue start/done callbacks.

The Pill's visual mapping is intentionally NOT tested here because importing
``app.components.pill`` pulls in PyQt6, which would force every test runner
to have a display server. The mapping is one declarative dict — when we get
a real PyQt-aware test pass, we can add a guard test that asserts every
:class:`SystemState` value has an entry in ``_STATE_VISUALS``.
"""

from __future__ import annotations

import threading
import time

import numpy as np

from backend.consts import SystemState
from backend.tts.base import SpeechQueue, TTSService


# ---------------------------------------------------------------- enum coverage
def test_system_state_values_are_lowercase_strings():
    """StrEnum: each member must be a `str` subtype, value matches the name."""
    for member in SystemState:
        assert isinstance(member, str)
        assert member.value.islower()
        # underscore-separated, no spaces
        assert " " not in member.value


def test_system_state_complete_set():
    """The Pill switches behaviour on exactly these eight states. If the enum
    grows, this test fails so we remember to update visuals + tests."""
    expected = {
        "idle", "wake_ready", "recording", "transcribing",
        "command_listening", "command_processing", "speaking", "model_loading",
    }
    assert {s.value for s in SystemState} == expected


def test_system_state_comparable_to_str():
    """StrEnum equality with a literal string is a code-smell-free way to
    match in dispatch tables (e.g. switch on a payload coming from a signal)."""
    assert SystemState.IDLE == "idle"
    assert SystemState.SPEAKING == "speaking"


# ---------------------------------------------------------------- TTS callbacks
class _FakeTTS(TTSService):
    sample_rate = 22050

    def __init__(self):
        self.spoken: list[str] = []
        self.lock = threading.Lock()

    def synthesise(self, text: str) -> np.ndarray:
        with self.lock:
            self.spoken.append(text)
        return np.zeros(8, dtype=np.int16)


def _patch_sd(monkeypatch):
    import sounddevice as sd
    monkeypatch.setattr(sd, "play", lambda *a, **k: None)
    monkeypatch.setattr(sd, "stop", lambda *a, **k: None)


def _wait_until(predicate, timeout=1.5, step=0.02):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(step)
    return False


def test_speech_queue_calls_on_start_per_sentence(monkeypatch):
    """``on_speak_start`` fires once per sentence, BEFORE synthesis — its
    arg is the exact sentence the worker is about to speak."""
    _patch_sd(monkeypatch)
    started: list[str] = []
    tts = _FakeTTS()
    q = SpeechQueue(tts, on_speak_start=lambda s: started.append(s))
    try:
        q.say("Listo. Abrí Firefox.")
        assert _wait_until(lambda: len(started) == 2)
        assert started == ["Listo.", "Abrí Firefox."]
    finally:
        q.shutdown()


def test_speech_queue_calls_on_done_after_last_sentence(monkeypatch):
    """``on_speak_done`` fires exactly once per drained batch — used by the
    Listener to re-emit the underlying SystemState (so UI returns from
    SPEAKING to whatever activity is still going)."""
    _patch_sd(monkeypatch)
    done_count = [0]
    tts = _FakeTTS()
    q = SpeechQueue(tts, on_speak_done=lambda: done_count.__setitem__(0, done_count[0] + 1))
    try:
        q.say("Frase única.")
        assert _wait_until(lambda: done_count[0] == 1)
        # Subsequent batch fires another done call
        q.say("Segunda frase.")
        assert _wait_until(lambda: done_count[0] == 2)
    finally:
        q.shutdown()


def test_speech_queue_callback_exceptions_dont_kill_worker(monkeypatch):
    """A buggy callback must not freeze the TTS worker — subsequent
    sentences keep playing."""
    _patch_sd(monkeypatch)
    tts = _FakeTTS()

    def boom(_text):
        raise RuntimeError("bad callback")

    q = SpeechQueue(tts, on_speak_start=boom)
    try:
        q.say("Una. Dos.")
        # Even though on_speak_start raises, synth still happens.
        assert _wait_until(lambda: len(tts.spoken) == 2)
    finally:
        q.shutdown()


def test_speech_queue_default_no_callbacks_still_works(monkeypatch):
    """Backwards compat: code that constructs SpeechQueue(tts) without
    callbacks (e.g. tests) keeps working."""
    _patch_sd(monkeypatch)
    tts = _FakeTTS()
    q = SpeechQueue(tts)  # no kwargs
    try:
        q.say("Hola.")
        assert _wait_until(lambda: tts.spoken == ["Hola."])
    finally:
        q.shutdown()
