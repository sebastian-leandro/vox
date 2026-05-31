"""Qt adapter — bridges the neutral :class:`backend.bus.EventBus` to Qt signals.

The backend knows nothing about Qt; it publishes :mod:`contracts.events`. This
adapter is the ONLY place those events meet PyQt: it re-emits each as a Qt signal
with the same name/shape the old ``Bridge`` exposed, so widgets connect unchanged.

Thread-safety: ``on_event`` runs on whichever thread published the event (audio /
worker). Emitting a Qt signal from another thread is safe — Qt queues it to each
receiver's thread (widgets live on the GUI thread).
"""

from __future__ import annotations

from PyQt6.QtCore import QObject, pyqtSignal

from contracts.events import (
    AudioChunk, CommandListening, CommandResult, FinalDone, ModelLoading,
    ModelReady, StartRecording, StateChanged, StopRecording, TextChunk, WakeUp,
)


class QtBridge(QObject):
    # Recording flow
    start_recording = pyqtSignal()
    stop_recording = pyqtSignal()
    audio_chunk = pyqtSignal(object)
    text_chunk = pyqtSignal(str)
    final_done = pyqtSignal(str)

    # Wake word
    wake_up = pyqtSignal()

    # Settings / model reload. settings_changed is UI→backend (emitted by the
    # settings dialog on SAVE, wired to the backend in main); the rest are
    # backend→UI. preview_changed is UI→UI ONLY: the settings dialog emits it
    # while editing so the surface live-applies cheap visual prefs (pill
    # visibility) — the backend does NOT listen to it (no grammar/model reload).
    settings_changed = pyqtSignal()
    preview_changed = pyqtSignal()
    model_loading = pyqtSignal()
    model_ready = pyqtSignal()

    # Command mode
    command_listening = pyqtSignal()
    command_result = pyqtSignal(str, bool, str)   # raw_text, ok, message

    # High-level activity for the status UI: (SystemState, details: dict | None)
    state_changed = pyqtSignal(object, object)

    def on_event(self, event: object) -> None:
        """Translate one backend event into its Qt signal. Subscribed to the
        EventBus in :func:`main.main`."""
        match event:
            case StartRecording():
                self.start_recording.emit()
            case StopRecording():
                self.stop_recording.emit()
            case WakeUp():
                self.wake_up.emit()
            case CommandListening():
                self.command_listening.emit()
            case ModelLoading():
                self.model_loading.emit()
            case ModelReady():
                self.model_ready.emit()
            case AudioChunk(data=data):
                self.audio_chunk.emit(data)
            case TextChunk(text=text):
                self.text_chunk.emit(text)
            case FinalDone(text=text):
                self.final_done.emit(text)
            case CommandResult(raw_text=raw_text, ok=ok, message=message):
                self.command_result.emit(raw_text, ok, message)
            case StateChanged(state=state, details=details):
                self.state_changed.emit(state, details)
