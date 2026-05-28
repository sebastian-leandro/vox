"""SettingsWindow — tabbed preferences (replaces the older SettingsDialog).

Three tabs:
  - Transcripción : Whisper model / language / wake word.
  - Comandos      : agent + classifier models, AI backend, TTS toggle/voice,
                    live VRAM panel.
  - Interfaz      : UI language, status pill toggles, system notifications.

Modal, frameless, centered on screen. Saving emits ``bridge.settings_changed``
which the Listener (and Pill, and MainWindow) all consume.
"""

from __future__ import annotations

import os

from PyQt6.QtCore import Qt, QRectF, QSettings, QTimer
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QProgressBar, QPushButton, QTabWidget, QVBoxLayout, QWidget,
)

from app.client.i18n import UI_LANGUAGES, set_active_language, tr
from app.consts import APP_NAME, APP_VERSION
from app.client.styles.styles import (
    SETTINGS_BTN_CANCEL_STYLE, SETTINGS_BTN_SAVE_STYLE, SETTINGS_CARD_STYLE,
    SETTINGS_CHECKBOX_STYLE, SETTINGS_CLOSE_BTN_STYLE, SETTINGS_COMBO_STYLE,
    SETTINGS_INPUT_STYLE, SETTINGS_LABEL_STYLE, SETTINGS_PROGRESS_STYLE,
    SETTINGS_TABS_STYLE, SETTINGS_TITLE_STYLE,
)
from app.client.utils.models_catalog import DEFAULT_OLLAMA_MODELS, list_ollama_models
from app.client.utils.voices import display_label as voice_display, list_voices
from app.client.utils.vram import VRAMSnapshot, estimate_vram_load, read_vram, vram_gb_for_model
from app.consts import LANGUAGES, WHISPER_MODELS
from app.consts.schemas import AIBackend
from app.core.settings_manager import SettingsManager


WINDOW_WIDTH = 520


class SettingsWindow(QDialog):
    """Modal preferences window with three tabs. Construct, ``exec()``, and
    inspect the return value: truthy if the user clicked Save, falsy if Cancel
    or close. On save, the SettingsManager is updated and persisted in-place."""

    def __init__(self, settings: SettingsManager, parent=None):
        super().__init__(parent)
        self.settings = settings
        self._model_changed = False
        self._drag_pos = None  # tracks the cursor offset while dragging

        self.setWindowTitle("Settings")
        self.setFixedWidth(WINDOW_WIDTH)
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        # Translucent so the rounded-rect background we paint in paintEvent()
        # has clean edges — otherwise the WM draws a square opaque rectangle
        # behind us and the corners look chipped.
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)

        # Same QSettings slot the MainWindow uses for its own pos, but a
        # different key so the two windows persist independently.
        self._qt_settings = QSettings(APP_NAME, APP_VERSION)

        self._build_ui()
        self._load_current()

    # ------------------------------------------------------------------ layout
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # ---- header: title + close button -------------------------------
        hdr = QHBoxLayout()
        hdr.setSpacing(8)
        self._title_lbl = QLabel(tr("settings.title"))
        self._title_lbl.setStyleSheet(SETTINGS_TITLE_STYLE)
        hdr.addWidget(self._title_lbl)
        hdr.addStretch()
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(26, 26)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet(SETTINGS_CLOSE_BTN_STYLE)
        close_btn.clicked.connect(self.reject)
        hdr.addWidget(close_btn)
        root.addLayout(hdr)

        # ---- tabs -------------------------------------------------------
        self._tabs = QTabWidget()
        self._tabs.setStyleSheet(SETTINGS_TABS_STYLE)
        self._tabs.addTab(self._build_tab_transcription(), tr("settings.tab.transcription"))
        self._tabs.addTab(self._build_tab_commands(), tr("settings.tab.commands"))
        self._tabs.addTab(self._build_tab_interface(), tr("settings.tab.interface"))
        root.addWidget(self._tabs, stretch=1)

        # ---- footer: cancel + save --------------------------------------
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()
        self._cancel_btn = QPushButton(tr("settings.cancel"))
        self._cancel_btn.setFixedWidth(110)
        self._cancel_btn.setStyleSheet(SETTINGS_BTN_CANCEL_STYLE)
        self._cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(self._cancel_btn)

        self._save_btn = QPushButton(tr("settings.save"))
        self._save_btn.setFixedWidth(110)
        self._save_btn.setStyleSheet(SETTINGS_BTN_SAVE_STYLE)
        self._save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._save_btn.clicked.connect(self._save)
        btn_row.addWidget(self._save_btn)
        root.addLayout(btn_row)

    # ----------------------------------------------------- tab: transcription
    def _build_tab_transcription(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(8)

        self._lang_combo = self._labelled_combo(
            lay, "settings.language",
            [(name, code) for code, name in LANGUAGES],
            help_key="settings.help.language",
        )

        self._model_combo = self._labelled_combo(
            lay, "settings.whisper_model",
            # Show Whisper model + VRAM hint, same idea as the LLM combos
            [(f"{m} — ~{vram_gb_for_model(m):.1f} GB" if vram_gb_for_model(m) else m, m)
             for m in WHISPER_MODELS],
            help_key="settings.help.whisper_model",
        )

        self._wake_input = self._labelled_input(
            lay, "settings.wake_word",
            placeholder_key="settings.wake_word.placeholder",
            help_key="settings.help.wake_word",
        )

        lay.addStretch()
        return page

    # --------------------------------------------------------- tab: commands
    def _build_tab_commands(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(8)

        model_items = self._model_combo_items()

        self._agent_combo = self._labelled_combo(
            lay, "settings.agent_model", model_items,
            editable=True, help_key="settings.help.agent_model",
        )
        self._classifier_combo = self._labelled_combo(
            lay, "settings.classifier_model", model_items,
            editable=True, help_key="settings.help.classifier_model",
        )
        self._backend_combo = self._labelled_combo(
            lay, "settings.ai_backend", self._backend_combo_items(),
            help_key="settings.help.ai_backend",
        )

        # Command wake word — second free-text input next to the dictation one.
        self._cmd_wake_input = self._labelled_input(
            lay, "settings.command_wake_word",
            placeholder_key="settings.command_wake_word.placeholder",
            help_key="settings.help.command_wake_word",
        )

        # TTS — toggle + voice combobox (editable so users can type custom voices).
        self._tts_chk = self._checkbox(
            lay, "settings.tts_enabled", help_key="settings.help.tts_enabled",
        )
        self._tts_voice_combo = self._labelled_combo(
            lay, "settings.tts_voice",
            [(voice_display(v), v) for v in list_voices()],
            editable=True, help_key="settings.help.tts_voice",
        )

        # VRAM panel: live readout. Hides itself if no NVIDIA GPU is detected.
        self._vram_panel = _VRAMPanel(self.settings)
        lay.addWidget(self._vram_panel)

        lay.addStretch()
        return page

    # -------------------------------------------------------- tab: interface
    def _build_tab_interface(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(8)

        self._ui_lang_combo = self._labelled_combo(
            lay, "settings.ui_language",
            [(name, code) for code, name in UI_LANGUAGES],
            help_key="settings.help.ui_language",
        )

        self._pill_enabled_chk = self._checkbox(
            lay, "settings.pill_enabled", help_key="settings.help.pill_enabled",
        )
        self._pill_always_chk  = self._checkbox(
            lay, "settings.pill_always_visible", help_key="settings.help.pill_always_visible",
        )
        self._notif_chk        = self._checkbox(
            lay, "settings.show_notifications", help_key="settings.help.show_notifications",
        )

        lay.addStretch()
        return page

    # --------------------------------------------------------- helpers (UI)
    def _field_label(self, label_key: str, help_key: str | None = None) -> QWidget:
        """Build a "Label  ⓘ" row. ``help_key`` is an i18n key whose value
        becomes the tooltip shown on hover over the info button. If ``None``,
        no info button is rendered.

        Returned widget wraps the row in a QWidget so callers can append it
        directly to a vertical layout."""
        wrap = QWidget()
        row = QHBoxLayout(wrap)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        lbl = QLabel(tr(label_key))
        lbl.setStyleSheet(SETTINGS_LABEL_STYLE)
        row.addWidget(lbl)
        if help_key is not None:
            info = QLabel("ⓘ")
            info.setStyleSheet(
                "QLabel{color:rgba(140,140,150,220);font-size:12px;"
                "background:transparent;border:none;}"
            )
            info.setToolTip(tr(help_key))
            info.setCursor(Qt.CursorShape.WhatsThisCursor)
            row.addWidget(info)
        row.addStretch()
        return wrap

    def _labelled_combo(
        self, parent_layout: QVBoxLayout, label_key: str,
        items: list[tuple[str, object]],
        editable: bool = False, help_key: str | None = None,
    ) -> QComboBox:
        """Append a (label + ⓘ) row plus a combobox to ``parent_layout`` and
        return the combo. ``items`` is a list of ``(display, data)`` tuples."""
        parent_layout.addWidget(self._field_label(label_key, help_key))
        combo = QComboBox()
        combo.setStyleSheet(SETTINGS_COMBO_STYLE)
        combo.setEditable(editable)
        for display, data in items:
            combo.addItem(display, data)
        parent_layout.addWidget(combo)
        return combo

    def _labelled_input(
        self, parent_layout: QVBoxLayout, label_key: str,
        placeholder_key: str | None = None, help_key: str | None = None,
    ) -> QLineEdit:
        parent_layout.addWidget(self._field_label(label_key, help_key))
        inp = QLineEdit()
        inp.setStyleSheet(SETTINGS_INPUT_STYLE)
        if placeholder_key:
            inp.setPlaceholderText(tr(placeholder_key))
        parent_layout.addWidget(inp)
        return inp

    def _checkbox(self, parent_layout: QVBoxLayout, label_key: str,
                   help_key: str | None = None) -> QCheckBox:
        # Checkbox carries its own label, so the ⓘ goes RIGHT of the checkbox
        # text on the same row instead of in a separate header row.
        wrap = QWidget()
        row = QHBoxLayout(wrap)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        chk = QCheckBox(tr(label_key))
        chk.setStyleSheet(SETTINGS_CHECKBOX_STYLE)
        row.addWidget(chk)
        if help_key is not None:
            info = QLabel("ⓘ")
            info.setStyleSheet(
                "QLabel{color:rgba(140,140,150,220);font-size:12px;"
                "background:transparent;border:none;}"
            )
            info.setToolTip(tr(help_key))
            info.setCursor(Qt.CursorShape.WhatsThisCursor)
            row.addWidget(info)
        row.addStretch()
        parent_layout.addWidget(wrap)
        return chk

    # Build an enriched model list: installed in Ollama + curated suggestions,
    # each rendered as "name — ~X GB" so the user sees footprint at a glance.
    def _model_combo_items(self) -> list[tuple[str, str]]:
        installed = set(list_ollama_models())
        # Ordered: installed first, then the curated suggestions not already
        # installed (so they're discoverable but de-prioritised).
        ordered: list[str] = sorted(installed) + [m for m in DEFAULT_OLLAMA_MODELS if m not in installed]
        items: list[tuple[str, str]] = []
        for name in ordered:
            gb = vram_gb_for_model(name)
            label = f"{name} — ~{gb:.1f} GB" if gb is not None else name
            items.append((label, name))
        return items

    # AI backend labels: human-readable rendering of the AIBackend enum so the
    # combobox shows "Local (Ollama)" / "OpenAI (cloud)" instead of raw enums.
    def _backend_combo_items(self) -> list[tuple[str, AIBackend]]:
        labels = {
            AIBackend.LOCAL: "Local (Ollama)",
            AIBackend.OPENAI: "OpenAI (cloud)",
        }
        return [(labels.get(b, b.value), b) for b in AIBackend]

    # ----------------------------------------------------- load + save logic
    def _load_current(self) -> None:
        # Transcription
        idx = self._lang_combo.findData(self.settings.language)
        if idx >= 0:
            self._lang_combo.setCurrentIndex(idx)
        idx = self._model_combo.findData(self.settings.whisper_model)
        if idx >= 0:
            self._model_combo.setCurrentIndex(idx)
        self._wake_input.setText(self.settings.wake_word)

        # Commands
        self._set_combo_value(self._agent_combo, self.settings.agent_model)
        self._set_combo_value(self._classifier_combo, self.settings.classifier_model)
        idx = self._backend_combo.findData(self.settings.ai_backend)
        if idx >= 0:
            self._backend_combo.setCurrentIndex(idx)
        self._cmd_wake_input.setText(self.settings.command_wake_word)
        self._tts_chk.setChecked(self.settings.tts_enabled)
        self._set_combo_value(self._tts_voice_combo, self.settings.tts_voice)

        # Interface
        idx = self._ui_lang_combo.findData(self.settings.ui_language)
        if idx >= 0:
            self._ui_lang_combo.setCurrentIndex(idx)
        self._pill_enabled_chk.setChecked(self.settings.pill_enabled)
        self._pill_always_chk.setChecked(self.settings.pill_always_visible)
        self._notif_chk.setChecked(self.settings.show_notifications)

    def _set_combo_value(self, combo: QComboBox, value: str) -> None:
        """For editable combos: select if exists, else inject as current text."""
        idx = combo.findData(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)
        else:
            combo.setEditText(value)

    def _save(self) -> None:
        old_model = self.settings.whisper_model

        # Transcription
        self.settings.set("language", self._lang_combo.currentData())
        self.settings.set("whisper_model", self._model_combo.currentData() or self._model_combo.currentText())
        wake = self._wake_input.text().strip().lower()
        if wake:
            self.settings.set("wake_word", wake)

        # Commands
        self.settings.set("agent_model", self._agent_combo.currentText().strip())
        self.settings.set("classifier_model", self._classifier_combo.currentText().strip())
        backend = self._backend_combo.currentData()
        if isinstance(backend, AIBackend):
            self.settings.set("ai_backend", backend.value)
        cmd_wake = self._cmd_wake_input.text().strip().lower()
        if cmd_wake:
            self.settings.set("command_wake_word", cmd_wake)
        self.settings.set("tts_enabled", self._tts_chk.isChecked())
        # tts_voice: prefer the combo's bound data (the raw voice id) over the
        # display text (which is the pretty label "en-GB · cori (high)").
        voice = (self._tts_voice_combo.currentData()
                 or self._tts_voice_combo.currentText().strip()
                 or "en_GB-cori-high")
        self.settings.set("tts_voice", voice)

        # Interface
        new_ui_lang = self._ui_lang_combo.currentData() or "es"
        self.settings.set("ui_language", new_ui_lang)
        self.settings.set("pill_enabled", self._pill_enabled_chk.isChecked())
        self.settings.set("pill_always_visible", self._pill_always_chk.isChecked())
        self.settings.set("show_notifications", self._notif_chk.isChecked())

        self.settings.save()
        # Apply UI language immediately so any post-save UI work sees it.
        set_active_language(new_ui_lang)
        self._model_changed = self._model_combo.currentText() != old_model
        self.accept()

    @property
    def model_changed(self) -> bool:
        return self._model_changed

    # ------------------------------------------------------------ position
    def showEvent(self, ev):  # noqa: D401 (Qt callback)
        super().showEvent(ev)
        self._restore_position()

    def _restore_position(self) -> None:
        """Re-apply the saved drag position, or center on first run."""
        saved = self._qt_settings.value("settings_window_pos")
        if saved:
            self.move(saved)
            return
        scr = QApplication.primaryScreen()
        if scr:
            g = scr.availableGeometry()
            self.move(
                g.x() + (g.width() - self.width()) // 2,
                g.y() + (g.height() - self.height()) // 2,
            )

    # ------------------------------------------------------------ drag
    # Same idiom MainWindow + Pill use: track the cursor offset on press,
    # move the window on motion, persist on release. Wayland needs the
    # native startSystemMove fallback (it doesn't allow client-side moves).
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

    def mouseReleaseEvent(self, ev):  # noqa: ARG002 (Qt sig)
        if self._drag_pos:
            self._qt_settings.setValue("settings_window_pos", self.pos())
            self._drag_pos = None

    # ------------------------------------------------------------ paint
    def paintEvent(self, _):
        """Hand-painted rounded-rect background. We bypass QSS for the frame
        because QSS `border-radius` doesn't clip the underlying WM rectangle —
        the corners look chipped without WA_TranslucentBackground + manual paint."""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg = QPainterPath()
        bg.addRoundedRect(QRectF(0, 0, self.width(), self.height()), 14, 14)
        p.fillPath(bg, QColor(28, 28, 30, 242))
        p.setPen(QPen(QColor(58, 58, 60, 180), 0.5))
        p.drawPath(bg)
        p.end()

    # Start/stop the VRAM panel's poll timer with the dialog lifecycle.
    def closeEvent(self, ev):
        self._vram_panel.stop()
        super().closeEvent(ev)


# ----------------------------------------------------------------- VRAM panel
class _VRAMPanel(QFrame):
    """Live VRAM readout. Polls ``nvidia-smi`` every 2 s while visible. Hides
    itself entirely on systems without an NVIDIA GPU — there's nothing useful
    to show, and a panel with permanent "no GPU" text would just be noise."""

    POLL_MS = 2000

    def __init__(self, settings: SettingsManager, parent: QWidget | None = None):
        super().__init__(parent)
        self._settings = settings
        self.setStyleSheet(SETTINGS_CARD_STYLE)
        self._build_ui()
        self._timer = QTimer(self)
        self._timer.setInterval(self.POLL_MS)
        self._timer.timeout.connect(self._refresh)
        self._refresh()  # initial paint
        # If we got no snapshot, hide ourselves — no GPU = no panel.
        if self._last_snapshot is None:
            self.hide()
            return
        self._timer.start()

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(6)

        self._title_lbl = QLabel(tr("settings.vram.title"))
        self._title_lbl.setStyleSheet(SETTINGS_TITLE_STYLE)
        lay.addWidget(self._title_lbl)

        self._bar = QProgressBar()
        self._bar.setStyleSheet(SETTINGS_PROGRESS_STYLE)
        self._bar.setRange(0, 100)
        self._bar.setFixedHeight(10)
        lay.addWidget(self._bar)

        self._free_lbl = QLabel("")
        self._free_lbl.setStyleSheet(SETTINGS_LABEL_STYLE)
        lay.addWidget(self._free_lbl)

        self._est_lbl = QLabel("")
        self._est_lbl.setStyleSheet(SETTINGS_LABEL_STYLE)
        lay.addWidget(self._est_lbl)

        self._last_snapshot: VRAMSnapshot | None = None

    def _refresh(self) -> None:
        snap = read_vram()
        self._last_snapshot = snap
        if snap is None:
            return
        # Bar shows fraction USED (so it grows as memory fills up — same
        # mental model as a disk usage bar).
        pct = int(round((snap.used_gb / snap.total_gb) * 100)) if snap.total_gb else 0
        self._bar.setValue(pct)
        self._free_lbl.setText(tr(
            "settings.vram.free_of_total",
            free=f"{snap.free_gb:.1f}", total=f"{snap.total_gb:.1f}",
        ))
        est_total, _ = estimate_vram_load(
            agent_model=self._settings.agent_model,
            classifier_model=self._settings.classifier_model,
            whisper_model=self._settings.whisper_model,
            tts_enabled=self._settings.tts_enabled,
        )
        self._est_lbl.setText(tr(
            "settings.vram.estimated_load", est=f"{est_total:.1f}",
        ))

    def stop(self) -> None:
        self._timer.stop()
