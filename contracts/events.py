"""Boundary events — the vocabulary the backend publishes to any UI.

Pure frozen dataclasses: zero Qt, zero numpy. A Qt/QML client adapts these to
signals today (see ``client/qt_adapter.py``); a future web/Rust client could
receive the same events over IPC without the backend changing.

All events flow backend → UI. The one UI → backend notification (settings
saved) is handled directly by the glue in ``main.py`` (a Qt signal wired to the
backend), so no command type is needed yet.
"""

from __future__ import annotations

from dataclasses import dataclass

from contracts.enums import SystemState


@dataclass(frozen=True, slots=True)
class StartRecording:
    """Dictation recording began — UI should show the recording surface."""


@dataclass(frozen=True, slots=True)
class StopRecording:
    """Dictation recording stopped — transcription is finalizing."""


@dataclass(frozen=True, slots=True)
class WakeUp:
    """Dictation wake word detected — UI should appear in ready state."""


@dataclass(frozen=True, slots=True)
class CommandListening:
    """Command wake word heard — capturing one utterance."""


@dataclass(frozen=True, slots=True)
class ModelLoading:
    """Whisper model reload started."""


@dataclass(frozen=True, slots=True)
class ModelReady:
    """Whisper model reload finished."""


@dataclass(frozen=True, slots=True)
class AudioChunk:
    """A block of captured audio for the visualizer (int16 PCM ndarray)."""
    data: object


@dataclass(frozen=True, slots=True)
class TextChunk:
    """An incremental transcription chunk (dictation)."""
    text: str


@dataclass(frozen=True, slots=True)
class FinalDone:
    """The final dictation transcript ('' if nothing was heard)."""
    text: str


@dataclass(frozen=True, slots=True)
class CommandResult:
    """Outcome of a voice command run through the graph."""
    raw_text: str
    ok: bool
    message: str


@dataclass(frozen=True, slots=True)
class StateChanged:
    """High-level assistant activity transition for the status UI."""
    state: SystemState
    details: dict | None = None
