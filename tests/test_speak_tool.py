"""SpeakTool — the agent's own voice tool.

Tests: schema, validation, enqueue side-effect, opt-in registration in the
Tools dispatcher (only when a SpeechQueue is provided)."""

from __future__ import annotations

import numpy as np

from backend.consts.command.tools import ALWAYS_AVAILABLE_TOOLS
from backend.consts.schemas import ToolsEnum
from backend.tools.speak import SpeakTool
from backend.tools.tools import Tools
from backend.tts.base import SpeechQueue, TTSService


class _SilentTTS(TTSService):
    sample_rate = 22050
    def synthesise(self, text: str) -> np.ndarray:    # noqa: ARG002
        return np.zeros(0, dtype=np.int16)


class _RecordingSpeech:
    """Mimics SpeechQueue's surface without spawning a thread or touching sd."""
    def __init__(self):
        self.said: list[str] = []
        self.cancelled = 0

    def say(self, text: str) -> None:
        self.said.append(text)

    def cancel_all(self) -> None:
        self.cancelled += 1


# ----------------------------------------------------------- always-available
def test_speak_in_always_available_tools():
    """SPEAK travels in every turn — the agent can narrate any intent."""
    assert ToolsEnum.SPEAK in ALWAYS_AVAILABLE_TOOLS


# ----------------------------------------------------------- schema + validation
def test_speak_describe_schema(fake_platform):
    speech = _RecordingSpeech()
    td = SpeakTool(fake_platform, speech).describe()
    assert td.name == "speak"
    assert "text" in td.parameters["properties"]
    assert td.parameters["required"] == ["text"]


def test_speak_rejects_missing_text(fake_platform):
    speech = _RecordingSpeech()
    r = SpeakTool(fake_platform, speech).run({})
    assert not r.ok and "text" in r.message
    assert speech.said == []


def test_speak_rejects_empty_text(fake_platform):
    speech = _RecordingSpeech()
    r = SpeakTool(fake_platform, speech).run({"text": "   "})
    assert not r.ok


def test_speak_enqueues_into_speech(fake_platform):
    speech = _RecordingSpeech()
    r = SpeakTool(fake_platform, speech).run({"text": "Hola usuario."})
    assert r.ok
    assert "dicho" in r.message and "Hola" in r.message
    assert speech.said == ["Hola usuario."]


def test_speak_truncates_runaway_text(fake_platform):
    speech = _RecordingSpeech()
    long = "a " * 1000
    SpeakTool(fake_platform, speech).run({"text": long})
    spoken = speech.said[0]
    assert len(spoken) <= 605                    # _MAX_TEXT (600) + ellipsis
    assert spoken.endswith("…")


# ----------------------------------------------------------- dispatcher wiring
def test_speak_tool_not_registered_without_speech(fake_platform):
    """Tools(platform) without speech: the LLM doesn't see a tool it can't use."""
    catalogue = Tools(fake_platform).definitions()
    assert "speak" not in {t.name for t in catalogue}


def test_speak_tool_registered_when_speech_provided(fake_platform, monkeypatch):
    """Tools(platform, speech=...) DOES register SpeakTool."""
    # SpeechQueue needs sd to exist; patch it to a no-op so the constructor
    # doesn't try to open an audio device on CI.
    import sounddevice as sd
    monkeypatch.setattr(sd, "play", lambda *a, **k: None)
    monkeypatch.setattr(sd, "stop", lambda *a, **k: None)
    speech = SpeechQueue(_SilentTTS())
    try:
        catalogue = Tools(fake_platform, speech=speech).definitions()
        assert "speak" in {t.name for t in catalogue}
    finally:
        speech.shutdown()
