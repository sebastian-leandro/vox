"""PyQt signal bridge for cross-thread communication."""

from PyQt6.QtCore import QObject, pyqtSignal


class Bridge(QObject):
    # Recording flow
    start_recording = pyqtSignal()
    stop_recording = pyqtSignal()
    audio_chunk = pyqtSignal(object)
    text_chunk = pyqtSignal(str)
    final_done = pyqtSignal(str)

    # Wake word
    wake_up = pyqtSignal()

    # Settings / model reload
    settings_changed = pyqtSignal()
    model_loading = pyqtSignal()
    model_ready = pyqtSignal()

    # Command mode (Jarvis)
    command_listening = pyqtSignal()              # wake word heard, capturing
    command_result = pyqtSignal(str, bool, str)   # raw_text, ok, message

    # System state — high-level activity of the assistant. Single channel that
    # the Pill (and future UI widgets) consume to know "what's happening now".
    # Payload: (SystemState, details: dict | None).
    # The details dict is opt-in extra context per state (e.g. the text being
    # spoken, the model being loaded). Consumers MAY ignore it.
    state_changed = pyqtSignal(object, object)
