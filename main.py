#!/usr/bin/env python3
"""Vox — Voice dictation with real-time streaming UI.

Entry point: run this file to start the application.
Say the wake word (default: "transcription") to show the window,
then "start recording" to begin and "stop recording" to end.
"""

import os
import signal
import sys
import threading

# Qt platform auto-detection — only needed on Linux (Wayland/XWayland).
# macOS uses the native Cocoa backend automatically.
if sys.platform != "darwin" and not os.environ.get("QT_QPA_PLATFORM"):
    xauth = os.environ.get("XAUTHORITY", "")
    display = os.environ.get("DISPLAY", "")
    wayland = os.environ.get("WAYLAND_DISPLAY", "")
    if display and xauth and os.path.exists(xauth):
        os.environ["QT_QPA_PLATFORM"] = "xcb"
    elif wayland:
        os.environ["QT_QPA_PLATFORM"] = "wayland"

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from app.consts import START_KEYWORDS, STOP_KEYWORDS
from app.core.bridge import Bridge
from app.core.listener import Listener
from app.core.settings_manager import SettingsManager
from app.client.components.pill import Pill
from app.client.components.window import MainWindow
from app.client.i18n import set_active_language
from app.platform import get_platform


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")

    signal.signal(signal.SIGINT, lambda *_: app.quit())
    sig_timer = QTimer()
    sig_timer.start(200)
    sig_timer.timeout.connect(lambda: None)

    settings = SettingsManager()
    # Apply the persisted UI language BEFORE constructing any widget, so the
    # first paint already uses the right strings.
    set_active_language(settings.ui_language)
    bridge = Bridge()
    platform = get_platform()
    win = MainWindow(settings, bridge, platform.copy_to_clipboard)
    listener = Listener(bridge, settings, platform)

    # Persistent status pill — instantiated only when enabled in settings.
    # The pill self-subscribes to `state_changed` + `settings_changed` so no
    # other wiring is needed here. Held in a name to keep it alive (Qt would
    # GC an unreferenced top-level widget).
    pill = Pill(settings, bridge) if settings.pill_enabled else None
    _ = pill  # silence unused-var linters; lifetime is what matters

    # Recording flow
    bridge.start_recording.connect(win.start_recording)
    bridge.stop_recording.connect(win.stop_recording)
    bridge.audio_chunk.connect(win.bars.push_audio)
    bridge.text_chunk.connect(win.append_chunk)
    bridge.final_done.connect(win.set_final)

    # Wake word
    bridge.wake_up.connect(win.wake_up)

    # Settings / model reload
    bridge.settings_changed.connect(listener.on_settings_changed)
    bridge.settings_changed.connect(win.on_settings_changed)  # refresh UI language
    bridge.model_loading.connect(win.on_model_loading)
    bridge.model_ready.connect(win.on_model_ready)

    # Command mode (Jarvis) — Fase 1 feedback via terminal + system notification.
    # The rich on-screen terminal panel arrives in Fase 3.
    bridge.command_listening.connect(lambda: print("[*] (UI) Jarvis listening..."))
    bridge.command_result.connect(lambda text, ok, msg: print(f"[*] (UI) {'✓' if ok else '✗'} {msg}"))

    app.aboutToQuit.connect(listener.shutdown)

    thread = threading.Thread(target=listener.run, daemon=True)
    thread.start()

    wake = settings.wake_word
    print("=" * 50)
    print("  Vox")
    print("=" * 50)
    print(f'  "{wake}" \u2192 show window')
    print(f'  "{START_KEYWORDS[0]}" \u2192 start recording')
    print(f'  "{STOP_KEYWORDS[0]}" \u2192 stop + copy to clipboard')
    print(f'  "{settings.command_wake_word}" \u2192 voice command (open apps)')
    print(f"  Language: {settings.language or 'auto'}")
    print(f"  Model: {settings.whisper_model}")
    print("  Ctrl+C to quit")
    print("=" * 50)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
