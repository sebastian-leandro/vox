"""EventBus — the neutral backend→UI boundary.

The backend publishes typed events (:mod:`contracts.events`); any UI subscribes
a handler. No Qt, no ``client`` imports: this is the agnostic seam that lets the
UI be swapped (Qt today, web/Rust tomorrow over IPC) without touching the brain.

The ``emit_*`` helpers mirror the former ``Bridge`` signal names so call sites
read naturally; each just wraps its arguments in the matching event dataclass.
"""

from __future__ import annotations

from collections.abc import Callable

from contracts.enums import SystemState
from contracts.events import (
    AudioChunk, CommandListening, CommandResult, FinalDone, ModelLoading,
    ModelReady, StartRecording, StateChanged, StopRecording, TextChunk, WakeUp,
)


class EventBus:
    def __init__(self) -> None:
        self._subscribers: list[Callable[[object], None]] = []

    def subscribe(self, handler: Callable[[object], None]) -> None:
        """Register a handler called (synchronously, on the publishing thread)
        for every event. Cross-thread delivery to the UI is the subscriber's
        job — the Qt adapter relies on Qt's queued signals for that."""
        self._subscribers.append(handler)

    def publish(self, event: object) -> None:
        for handler in self._subscribers:
            handler(event)

    # -- typed emitters (names mirror the former Bridge signals) --
    def emit_start_recording(self) -> None: self.publish(StartRecording())
    def emit_stop_recording(self) -> None: self.publish(StopRecording())
    def emit_wake_up(self) -> None: self.publish(WakeUp())
    def emit_command_listening(self) -> None: self.publish(CommandListening())
    def emit_model_loading(self) -> None: self.publish(ModelLoading())
    def emit_model_ready(self) -> None: self.publish(ModelReady())
    def emit_audio_chunk(self, data: object) -> None: self.publish(AudioChunk(data))
    def emit_text_chunk(self, text: str) -> None: self.publish(TextChunk(text))
    def emit_final_done(self, text: str) -> None: self.publish(FinalDone(text))

    def emit_command_result(self, raw_text: str, ok: bool, message: str) -> None:
        self.publish(CommandResult(raw_text, ok, message))

    def emit_state_changed(self, state: SystemState, details: dict | None = None) -> None:
        self.publish(StateChanged(state, details))
