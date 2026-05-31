"""QML settings dialog — owns its engine + SettingsViewModel.

Created fresh each time the gear is clicked. Uses the Material Quick Controls
style for modern dark form controls. The QML drives save/cancel via the VM
(``vm.save()`` persists + reloads the backend; ``vm.cancel()`` reverts the
live-applied prefs) and closes itself — there is no blocking ``exec()``.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import QUrl
from PyQt6.QtQml import QQmlApplicationEngine

from client.viewmodels.settings_vm import SettingsViewModel

# Force the Basic Controls style (read by Qt when the Controls plugin first
# initializes — the settings dialog is the only Controls user). Basic is compact
# and honors the dark `palette` we set on the window; the controls are then
# styled per-component. Forcing it makes the look deterministic across desktops
# (a KDE/GNOME default style would clash with our overrides).
os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"

_QML = Path(__file__).parent / "qml" / "SettingsWindow.qml"


class QmlSettings:
    def __init__(self, settings, bridge, preview_fn: Callable[[str], None] | None = None) -> None:
        self.vm = SettingsViewModel(settings, bridge, preview_fn)
        self._engine = QQmlApplicationEngine()
        self._engine.rootContext().setContextProperty("vm", self.vm)
        self._engine.load(QUrl.fromLocalFile(str(_QML)))
        roots = self._engine.rootObjects()
        if not roots:
            raise RuntimeError(f"Failed to load QML: {_QML}")
        self.window = roots[0]
        self.vm.start()  # begin VRAM polling while open
        self.window.visibleChanged.connect(self._on_visible_changed)

    def _on_visible_changed(self) -> None:
        try:
            if not self.window.property("visible"):
                self.vm.stop()  # closed → stop polling nvidia-smi
        except RuntimeError:
            pass  # window/VM already torn down (app shutdown) — nothing to stop
