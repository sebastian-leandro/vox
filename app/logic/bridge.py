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
