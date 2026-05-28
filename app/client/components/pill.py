"""Persistent status pill — small floating widget that reflects what the
assistant is doing at any moment (idle / listening / processing / speaking).

Lives independent of :class:`MainWindow`. The pill consumes a single signal —
``bridge.state_changed`` — and maps each :class:`SystemState` to a (color,
label) pair. No other input is needed.

Visibility model:
  - ``settings.pill_enabled``         — global on/off. Off = never instantiated.
  - ``settings.pill_always_visible``  — True keeps it on screen even in IDLE.
    False auto-hides on IDLE and reveals on the next non-idle state.
"""

from __future__ import annotations

import os

from PyQt6.QtCore import Qt, QPointF, QRectF, QSettings
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QWidget

from app.client.components.settings_window import SettingsWindow
from app.client.i18n import set_active_language, tr
from app.client.styles.styles import PILL_GEAR_STYLE, PILL_LABEL_STYLE
from app.consts import APP_NAME, APP_VERSION, SystemState
from app.core.bridge import Bridge
from app.core.settings_manager import SettingsManager


# Per-state visuals: dot color + i18n key for the label. We store the KEY,
# not the resolved string, so changing UI language at runtime updates labels
# on the next paint without rebuilding the dict.
#
# Colors:
#   IDLE / WAKE_READY  → calm blue   (system is alive but not busy)
#   RECORDING          → red          (capture in progress)
#   TRANSCRIBING / COMMAND_PROCESSING → amber (working)
#   COMMAND_LISTENING  → cyan          (mic open, distinct from dictation)
#   SPEAKING           → green         (audio output)
#   MODEL_LOADING      → gray          (transient, no user action expected)
_STATE_VISUALS: dict[SystemState, tuple[QColor, str]] = {
    SystemState.IDLE:               (QColor(120, 120, 128, 180), "pill.idle"),
    SystemState.WAKE_READY:         (QColor(0,   122, 255, 230), "pill.wake_ready"),
    SystemState.RECORDING:          (QColor(255, 69,  58,  235), "pill.recording"),
    SystemState.TRANSCRIBING:       (QColor(255, 159, 10,  230), "pill.transcribing"),
    SystemState.COMMAND_LISTENING:  (QColor(100, 210, 255, 235), "pill.command_listening"),
    SystemState.COMMAND_PROCESSING: (QColor(255, 159, 10,  230), "pill.command_processing"),
    SystemState.SPEAKING:           (QColor(52,  199, 89,  235), "pill.speaking"),
    SystemState.MODEL_LOADING:      (QColor(142, 142, 147, 200), "pill.model_loading"),
}

PILL_WIDTH = 240
PILL_HEIGHT = 40


class Pill(QWidget):
    """Frameless always-on-top status pill. Drag-and-drop positionable, with
    its own ``QSettings`` slot for persisted geometry."""

    def __init__(self, settings: SettingsManager, bridge: Bridge):
        """The pill opens its own :class:`SettingsDialog` on gear click and
        emits ``bridge.settings_changed`` so the Listener picks up changes —
        no coupling with :class:`MainWindow` needed. It also listens to
        ``settings_changed`` itself to refresh its own visibility when the
        user toggles ``pill_enabled`` / ``pill_always_visible``."""
        super().__init__()
        self._settings_mgr = settings
        self._bridge = bridge

        self._state: SystemState = SystemState.IDLE
        self._drag_pos = None

        self.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(PILL_WIDTH, PILL_HEIGHT)

        self._qt_settings = QSettings(APP_NAME, APP_VERSION)

        # Layout: dot drawn in paintEvent (left), label centered, gear right.
        root = QHBoxLayout(self)
        root.setContentsMargins(28, 0, 6, 0)  # left margin leaves room for the dot
        root.setSpacing(6)

        self._label = QLabel(tr("pill.idle"))
        self._label.setStyleSheet(PILL_LABEL_STYLE)
        self._label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        root.addWidget(self._label, stretch=1)

        self._gear_btn = QPushButton("⚙")
        self._gear_btn.setFixedSize(26, 26)
        self._gear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._gear_btn.setStyleSheet(PILL_GEAR_STYLE)
        self._gear_btn.clicked.connect(self._on_gear_clicked)
        root.addWidget(self._gear_btn)

        self._restore_position()
        self._bridge.state_changed.connect(self.on_state_changed)
        # Refresh visibility when the user toggles pill_enabled /
        # pill_always_visible from the settings dialog.
        self._bridge.settings_changed.connect(self.refresh_visibility)
        self._apply_visibility()

    # ---- public API ----------------------------------------------------
    def on_state_changed(self, state, details):  # noqa: ARG002 (details reserved for future)
        """Slot for ``bridge.state_changed``. ``state`` is a :class:`SystemState`
        (StrEnum); ``details`` is an opt-in dict the pill currently ignores
        (reserved for showing extra context like the spoken text)."""
        self._state = state
        _, key = _STATE_VISUALS.get(state, (None, str(state)))
        self._label.setText(tr(key))
        self._apply_visibility()
        self.update()

    def refresh_visibility(self) -> None:
        """Re-evaluate visibility + language against settings — call this after
        the user changes any UI-related preference (``pill_*``, ``ui_language``)."""
        # Language might have changed: re-pull the label for the current state.
        set_active_language(self._settings_mgr.ui_language)
        _, key = _STATE_VISUALS.get(self._state, (None, ""))
        if key:
            self._label.setText(tr(key))
        self._apply_visibility()

    # ---- internals -----------------------------------------------------
    def _apply_visibility(self) -> None:
        if not self._settings_mgr.pill_enabled:
            self.hide()
            return
        if self._state == SystemState.IDLE and not self._settings_mgr.pill_always_visible:
            self.hide()
            return
        if not self.isVisible():
            self.show()

    def _on_gear_clicked(self) -> None:
        """Open the shared :class:`SettingsWindow`. On Save, emit
        ``settings_changed`` so the Listener (and any other consumer) reacts.
        The pill itself listens to that signal too — see :meth:`__init__`."""
        dialog = SettingsWindow(self._settings_mgr, self)
        if dialog.exec():
            self._bridge.settings_changed.emit()

    def _restore_position(self) -> None:
        saved = self._qt_settings.value("pill_pos")
        if saved:
            self.move(saved)
            return
        # Default: bottom-right, 16px margin — opposite corner from MainWindow
        # so they don't overlap on first run.
        scr = QApplication.primaryScreen()
        if scr:
            g = scr.availableGeometry()
            x = g.x() + g.width() - PILL_WIDTH - 16
            y = g.y() + g.height() - PILL_HEIGHT - 16
            self.move(x, y)

    # ---- drag ----------------------------------------------------------
    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = ev.globalPosition().toPoint() - self.pos()
            if os.environ.get("QT_QPA_PLATFORM") == "wayland":
                handle = self.windowHandle()
                if handle:
                    handle.startSystemMove()

    def mouseMoveEvent(self, ev):
        if (self._drag_pos and ev.buttons() & Qt.MouseButton.LeftButton and os.environ.get("QT_QPA_PLATFORM") != "wayland"):
            self.move(ev.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, ev):  # noqa: ARG002 (signature required by Qt)
        if self._drag_pos:
            self._qt_settings.setValue("pill_pos", self.pos())
            self._drag_pos = None

    # ---- paint ---------------------------------------------------------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Background — same rounded translucent card as MainWindow
        bg = QPainterPath()
        bg.addRoundedRect(QRectF(0, 0, self.width(), self.height()), self.height() / 2, self.height() / 2)
        p.fillPath(bg, QColor(28, 28, 30, 242))
        p.setPen(QPen(QColor(58, 58, 60, 180), 0.5))
        p.drawPath(bg)

        # State dot — left side, vertically centered
        dot_color, _ = _STATE_VISUALS.get(self._state, (QColor(142, 142, 147, 180), ""))
        p.setBrush(dot_color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(16, self.height() / 2), 5, 5)

        p.end()
