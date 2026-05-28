"""Main floating window — recording indicator, timer, and transcript display."""

import os
import time
from collections.abc import Callable

from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF, QSettings
from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QPainterPath
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout,
    QHBoxLayout, QTextEdit,
)

from app.client.components.settings_window import SettingsWindow
from app.client.components.visualizer import BarVisualizer
from app.client.consts.ui import WIN_WIDTH, CARD_H
from app.client.i18n import set_active_language, tr
from app.client.styles.styles import (
    HEADER_LABEL_STYLE, TEXT_EDIT_STYLE,
    COPY_BTN_DEFAULT_STYLE, COPY_BTN_COPIED_STYLE,
    SETTINGS_GEAR_STYLE,
)
from app.consts import APP_VERSION, APP_NAME, LANGUAGES
from app.core.bridge import Bridge
from app.core.settings_manager import SettingsManager


class MainWindow(QWidget):
    def __init__(
        self,
        settings: SettingsManager,
        bridge: Bridge,
        copy_fn: Callable[[str], None],
    ):
        super().__init__()
        self._settings_mgr = settings
        self._bridge = bridge
        self._copy_fn = copy_fn

        self.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(WIN_WIDTH)

        self._qt_settings = QSettings(APP_NAME, APP_VERSION)
        self._drag_pos = None
        self._recording = False
        self._ready = False
        self._dot_opacity = 1.0
        self._dot_up = False
        self._elapsed = 0.0
        self._t0 = 0.0
        self._status = ""
        self._hide_gen = 0  # generation counter for auto-hide timers

        # Typewriter
        self._shown_text = ""
        self._queue = ""
        self._full_transcript = ""

        # --- Layout ---
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._card_spacer = QWidget()
        self._card_spacer.setFixedHeight(CARD_H)
        self._card_spacer.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        root.addWidget(self._card_spacer)

        self.bars = BarVisualizer(self._card_spacer)
        self.bars.move((WIN_WIDTH - self.bars.width()) // 2, 36)

        # Settings gear button (top-right of card)
        self._gear_btn = QPushButton("\u2699")
        self._gear_btn.setParent(self)
        self._gear_btn.setFixedSize(28, 28)
        self._gear_btn.move(WIN_WIDTH - 36, 8)
        self._gear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._gear_btn.setStyleSheet(SETTINGS_GEAR_STYLE)
        self._gear_btn.clicked.connect(self._open_settings)
        self._gear_btn.hide()

        # Transcript area
        self._tx_box = QWidget()
        tx_lay = QVBoxLayout(self._tx_box)
        tx_lay.setContentsMargins(14, 6, 14, 10)
        tx_lay.setSpacing(4)

        hdr = QHBoxLayout()
        self._header_lbl = QLabel(tr("window.transcription_label"))
        self._header_lbl.setStyleSheet(HEADER_LABEL_STYLE)
        hdr.addWidget(self._header_lbl)
        hdr.addStretch()

        self._copy_btn = QPushButton(tr("window.copy.default"))
        self._copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._copy_btn.setFixedHeight(22)
        self._set_btn_default()
        self._copy_btn.clicked.connect(self._on_copy)
        self._copy_btn.hide()
        hdr.addWidget(self._copy_btn)
        tx_lay.addLayout(hdr)

        self._text = QTextEdit()
        self._text.setReadOnly(True)
        self._text.setFixedHeight(40)
        self._text.setStyleSheet(TEXT_EDIT_STYLE)
        self._text.setPlaceholderText(tr("window.placeholder.listening"))
        tx_lay.addWidget(self._text)

        root.addWidget(self._tx_box)

        # --- Timers ---
        self._dot_tmr = QTimer(self)
        self._dot_tmr.timeout.connect(self._pulse)
        self._dot_tmr.setInterval(50)

        self._clk_tmr = QTimer(self)
        self._clk_tmr.timeout.connect(self._tick)
        self._clk_tmr.setInterval(200)

        self._tw_tmr = QTimer(self)
        self._tw_tmr.timeout.connect(self._typewriter)
        self._tw_tmr.setInterval(20)

    # ---- public API ----
    def wake_up(self):
        """Wake word detected — show window in ready state."""
        self._recording = False
        self._ready = True
        self._status = tr("window.status.ready")
        self._shown_text = ""
        self._queue = ""
        self._full_transcript = ""
        self._text.clear()
        self._text.setPlaceholderText(tr("window.placeholder.say_start"))
        self._text.setFixedHeight(40)
        self._copy_btn.hide()
        self._gear_btn.show()
        self._restore_position()
        self.show()
        self._resize_win()
        self.update()
        # Auto-hide after 30s if still in ready state
        self._hide_gen += 1
        gen = self._hide_gen
        QTimer.singleShot(30000, lambda: self._try_hide(gen))

    def start_recording(self):
        self._recording = True
        self._ready = False
        self._status = tr("window.status.recording")
        self._t0 = time.monotonic()
        self._elapsed = 0.0
        self._shown_text = ""
        self._queue = ""
        self._full_transcript = ""
        self._text.clear()
        self._text.setPlaceholderText(tr("window.placeholder.listening"))
        self._text.setFixedHeight(40)
        self._copy_btn.hide()
        self._gear_btn.hide()
        self._dot_tmr.start()
        self._clk_tmr.start()
        self.bars.set_active(True)
        self._hide_gen += 1  # cancel any pending auto-hide
        self._restore_position()
        self.show()
        self._resize_win()
        self.update()

    def stop_recording(self):
        self._recording = False
        self._status = tr("window.status.processing")
        self.bars.set_active(False)
        self._dot_tmr.stop()
        self._clk_tmr.stop()
        self.update()

    def append_chunk(self, text: str):
        if not text:
            return
        sep = " " if self._shown_text or self._queue else ""
        self._queue += sep + text
        if not self._tw_tmr.isActive():
            self._tw_tmr.start()

    def set_final(self, text: str):
        self._tw_tmr.stop()
        self._full_transcript = text
        if text:
            self._shown_text = text
            self._text.setPlainText(text)
            self._status = tr("window.status.done")
            self._copy_btn.show()
            self._set_btn_default()
        else:
            self._text.setPlainText(tr("window.placeholder.no_speech"))
            self._status = tr("window.status.no_speech")
        self._gear_btn.show()
        self._resize_text()
        self._resize_win()
        self.update()
        self._hide_gen += 1
        gen = self._hide_gen
        QTimer.singleShot(12000, lambda: self._try_hide(gen))

    def on_model_loading(self):
        self._status = tr("window.status.loading_model")
        self._gear_btn.hide()
        self.update()

    def on_model_ready(self):
        self._status = tr("window.status.ready")
        self._gear_btn.show()
        self.update()

    def on_settings_changed(self):
        """Apply the freshly-saved UI language and refresh visible labels.
        Wired from the Bridge in :func:`main.main`. Idempotent."""
        set_active_language(self._settings_mgr.ui_language)
        self._header_lbl.setText(tr("window.transcription_label"))
        self._set_btn_default()  # re-pulls "Copy" label
        # Status text is owned by the active flow \u2014 only refresh static bits.
        self.update()

    # ---- internal ----
    def _try_hide(self, gen: int):
        if gen == self._hide_gen and not self._recording:
            self.hide()
            self._ready = False
            self._gear_btn.hide()

    def _open_settings(self):
        dialog = SettingsWindow(self._settings_mgr, self)
        if dialog.exec():
            self._bridge.settings_changed.emit()
            self.update()

    def _typewriter(self):
        if self._queue:
            n = min(3, len(self._queue))
            self._shown_text += self._queue[:n]
            self._queue = self._queue[n:]
            self._text.setPlainText(self._shown_text)
            sb = self._text.verticalScrollBar()
            sb.setValue(sb.maximum())
            self._resize_text()
            self._resize_win()
        else:
            self._tw_tmr.stop()

    def _resize_text(self):
        doc_h = self._text.document().size().height()
        self._text.setFixedHeight(min(180, max(40, int(doc_h) + 6)))

    def _resize_win(self):
        h = CARD_H + self._tx_box.sizeHint().height()
        self.setFixedHeight(h)

    def _restore_position(self):
        saved = self._qt_settings.value("pos")
        if saved:
            self.move(saved)
        else:
            scr = QApplication.primaryScreen()
            if scr:
                g = scr.availableGeometry()
                x = g.x() + g.width() - WIN_WIDTH - 16
                y = g.y() + 16
                self.move(x, y)

    def _pulse(self):
        if self._dot_up:
            self._dot_opacity += 0.07
            if self._dot_opacity >= 1.0:
                self._dot_opacity = 1.0
                self._dot_up = False
        else:
            self._dot_opacity -= 0.07
            if self._dot_opacity <= 0.25:
                self._dot_opacity = 0.25
                self._dot_up = True
        self.update()

    def _tick(self):
        self._elapsed = time.monotonic() - self._t0
        self.update()

    def _on_copy(self):
        if self._full_transcript:
            self._copy_fn(self._full_transcript)
            self._copy_btn.setText(tr("window.copy.copied"))
            self._copy_btn.setStyleSheet(COPY_BTN_COPIED_STYLE)
            QTimer.singleShot(1500, self._set_btn_default)

    def _set_btn_default(self):
        self._copy_btn.setText(tr("window.copy.default"))
        self._copy_btn.setStyleSheet(COPY_BTN_DEFAULT_STYLE)

    def _lang_display(self) -> str:
        lang = self._settings_mgr.language
        for code, name in LANGUAGES:
            if code == lang:
                return name
        return "Auto"

    # ---- drag ----
    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = ev.globalPosition().toPoint() - self.pos()
            if os.environ.get("QT_QPA_PLATFORM") == "wayland":
                handle = self.windowHandle()
                if handle:
                    handle.startSystemMove()

    def mouseMoveEvent(self, ev):
        if (self._drag_pos
                and ev.buttons() & Qt.MouseButton.LeftButton
                and os.environ.get("QT_QPA_PLATFORM") != "wayland"):
            self.move(ev.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, ev):
        if self._drag_pos:
            self._qt_settings.setValue("pos", self.pos())
            self._drag_pos = None

    # ---- paint ----
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Background
        bg = QPainterPath()
        bg.addRoundedRect(QRectF(0, 0, self.width(), self.height()), 14, 14)
        p.fillPath(bg, QColor(28, 28, 30, 242))
        p.setPen(QPen(QColor(58, 58, 60, 180), 0.5))
        p.drawPath(bg)

        # Status dot
        if self._recording:
            dc = QColor(255, 69, 58, int(self._dot_opacity * 255))
        elif self._ready:
            dc = QColor(0, 122, 255, 200)
        else:
            dc = QColor(142, 142, 147, 150)
        p.setBrush(dc)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(20, 22), 5, 5)

        # Status text
        f = QFont()
        f.setPointSize(12)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255))
        p.drawText(34, 27, self._status)

        # Right side: timer (recording) or config info (ready/done)
        if self._recording and self._elapsed > 0:
            m, s = int(self._elapsed) // 60, int(self._elapsed) % 60
            fs = QFont()
            fs.setPointSize(10)
            p.setFont(fs)
            p.setPen(QColor(142, 142, 147))
            p.drawText(self.width() - 48, 27, f"{m}:{s:02d}")
        elif self._ready or self._status.startswith("Done"):
            lang = self._settings_mgr.language or "auto"
            model = self._settings_mgr.whisper_model
            config = f"{lang} \u00b7 {model}"
            fs = QFont()
            fs.setPointSize(9)
            p.setFont(fs)
            p.setPen(QColor(142, 142, 147, 180))
            fm = p.fontMetrics()
            tw = fm.horizontalAdvance(config)
            p.drawText(self.width() - tw - 40, 27, config)

        # Separator
        p.setPen(QPen(QColor(58, 58, 60, 100), 0.5))
        p.drawLine(14, CARD_H, self.width() - 14, CARD_H)

        p.end()
