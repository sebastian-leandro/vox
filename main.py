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
    # Prefer NATIVE Wayland: QtQuick's scene graph needs a working GL/EGL
    # context, and on a Wayland session the XWayland/GLX path can fail to create
    # one (notably on NVIDIA) — native Wayland uses EGL and renders fine.
    # QtWidgets (CPU raster) didn't care, but QML does.
    if wayland:
        os.environ["QT_QPA_PLATFORM"] = "wayland"
    elif display and xauth and os.path.exists(xauth):
        os.environ["QT_QPA_PLATFORM"] = "xcb"

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from backend.bus import EventBus
from backend.consts import START_KEYWORDS, STOP_KEYWORDS
from backend.core.listener import Listener
from backend.core.settings_manager import SettingsManager
from backend.platform import get_platform
from client.qml_surface import QmlSurface
from client.i18n import set_active_language
from client.qt_adapter import QtBridge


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
    # Neutral backend→UI boundary: the Listener publishes events to the bus
    # (no Qt); the QtBridge adapter subscribes and re-emits them as Qt signals.
    bus = EventBus()
    bridge = QtBridge()
    bus.subscribe(bridge.on_event)
    platform = get_platform()
    listener = Listener(bus, settings, platform)

    # The single morphing surface (Dynamic Island): a dot at rest, expands into
    # the dictation card when active. Replaces the separate pill + dictation
    # windows. Its SurfaceViewModel self-subscribes to the QtBridge, so there is
    # no per-signal wiring here. Held in a name to keep the QML engine alive.
    surface = QmlSurface(settings, bridge)
    _ = surface

    # Settings save still drives the backend model/grammar reload:
    bridge.settings_changed.connect(listener.on_settings_changed)

    # Command mode — Fase 1 feedback via terminal + system notification.
    # The rich on-screen panel arrives in Fase 3. Reference the configured command
    # wake word (never a hardcoded brand) so the UI always reflects the user's name.
    bridge.command_listening.connect(
        lambda: print(f"[*] (UI) {settings.command_wake_word.title()} listening...")
    )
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
