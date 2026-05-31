"""QML surface — owns the QQmlApplicationEngine + SurfaceViewModel.

The single morphing window that replaces the separate pill + dictation windows.
The hosting window is chosen at runtime by :mod:`client.window` (layer-shell on
Wayland, classic frameless elsewhere); both embed the same ``SurfaceContent.qml``.

The window is a FIXED-size transparent container; the inner `island` morphs from a
content-hugging pill to the dictation card. Because the window is larger than the
visible island (and carries a drop shadow in the transparent margin), an input
MASK is applied here so the margin stays click-through — the mask tracks the island
as it animates/hides, and the shadow renders outside it (visual only).
"""

from __future__ import annotations

from PyQt6.QtCore import QObject, QRect, QTimer
from PyQt6.QtGui import QRegion
from PyQt6.QtQml import QQmlApplicationEngine

from client.viewmodels.surface_vm import SurfaceViewModel
from client.window import load_surface_window

_FALLBACK_WIN_W = 360


class QmlSurface:
    def __init__(self, settings, bridge) -> None:
        self._settings = settings
        self._bridge = bridge
        self._vm = SurfaceViewModel(settings, bridge)
        self._vm.openSettingsRequested.connect(self._open_settings)

        self._engine = QQmlApplicationEngine()
        self._engine.rootContext().setContextProperty("vm", self._vm)
        self._window, self._backend = load_surface_window(self._engine)
        print(f"[*] Surface overlay backend: {self._backend}")

        self._win_w = int(self._window.property("width") or _FALLBACK_WIN_W)

        self._mask_timer = QTimer()
        self._mask_timer.setSingleShot(True)
        self._mask_timer.setInterval(50)
        self._mask_timer.timeout.connect(self._apply_mask)

        self._island = self._window.findChild(QObject, "island")
        if self._island is not None:
            self._island.widthChanged.connect(self._mask_timer.start)
            self._island.heightChanged.connect(self._mask_timer.start)
        self._vm.changed.connect(self._mask_timer.start)
        self._apply_mask()

    def _apply_mask(self) -> None:
        if self._island is None:
            return
        if not self._vm.surfaceVisible:
            # Nothing visible → 1px sentinel so the whole window is click-through.
            self._window.setMask(QRegion(0, 0, 1, 1))
            return
        w = max(1, int(self._island.property("width") or 0))
        h = max(1, int(self._island.property("height") or 0))
        y = int(self._island.property("y") or 0)
        x = (self._win_w - w) // 2
        self._window.setMask(QRegion(QRect(x, y, w, h)))

    def _open_settings(self) -> None:
        from backend.tts.preview import preview_voice
        from client.qml_settings import QmlSettings
        self._settings_dialog = QmlSettings(self._settings, self._bridge, preview_voice)
