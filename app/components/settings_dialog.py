"""Settings dialog for configuring language, Whisper model, and wake word."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QLineEdit, QPushButton,
)

from app.config import WHISPER_MODELS, LANGUAGES
from app.logic.settings_manager import SettingsManager
from app.styles.styles import (
    SETTINGS_DIALOG_STYLE, SETTINGS_TITLE_STYLE, SETTINGS_LABEL_STYLE,
    SETTINGS_COMBO_STYLE, SETTINGS_INPUT_STYLE,
    SETTINGS_BTN_SAVE_STYLE, SETTINGS_BTN_CANCEL_STYLE,
)


class SettingsDialog(QDialog):
    def __init__(self, settings: SettingsManager, parent=None):
        super().__init__(parent)
        self.settings = settings
        self._model_changed = False
        self._setup_ui()
        self._load_current()

    def _setup_ui(self):
        self.setWindowTitle("Settings")
        self.setFixedWidth(280)
        self.setStyleSheet(SETTINGS_DIALOG_STYLE)
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        # Title
        title = QLabel("SETTINGS")
        title.setStyleSheet(SETTINGS_TITLE_STYLE)
        layout.addWidget(title)

        # Language
        lbl = QLabel("Language")
        lbl.setStyleSheet(SETTINGS_LABEL_STYLE)
        layout.addWidget(lbl)
        self._lang_combo = QComboBox()
        self._lang_combo.setStyleSheet(SETTINGS_COMBO_STYLE)
        for code, name in LANGUAGES:
            self._lang_combo.addItem(name, code)
        layout.addWidget(self._lang_combo)

        # Whisper model
        lbl = QLabel("Whisper Model")
        lbl.setStyleSheet(SETTINGS_LABEL_STYLE)
        layout.addWidget(lbl)
        self._model_combo = QComboBox()
        self._model_combo.setStyleSheet(SETTINGS_COMBO_STYLE)
        for model in WHISPER_MODELS:
            self._model_combo.addItem(model)
        layout.addWidget(self._model_combo)

        # Wake word
        lbl = QLabel("Wake Word")
        lbl.setStyleSheet(SETTINGS_LABEL_STYLE)
        layout.addWidget(lbl)
        self._wake_input = QLineEdit()
        self._wake_input.setStyleSheet(SETTINGS_INPUT_STYLE)
        self._wake_input.setPlaceholderText("e.g. transcription")
        layout.addWidget(self._wake_input)

        # Buttons
        layout.addSpacing(6)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setStyleSheet(SETTINGS_BTN_CANCEL_STYLE)
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("Save")
        save_btn.setStyleSheet(SETTINGS_BTN_SAVE_STYLE)
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self._save)

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _load_current(self):
        lang = self.settings.language
        idx = self._lang_combo.findData(lang)
        if idx >= 0:
            self._lang_combo.setCurrentIndex(idx)

        model = self.settings.whisper_model
        idx = self._model_combo.findText(model)
        if idx >= 0:
            self._model_combo.setCurrentIndex(idx)

        self._wake_input.setText(self.settings.wake_word)

    def _save(self):
        old_model = self.settings.whisper_model

        self.settings.set("language", self._lang_combo.currentData())
        self.settings.set("whisper_model", self._model_combo.currentText())

        wake = self._wake_input.text().strip().lower()
        if wake:
            self.settings.set("wake_word", wake)

        self.settings.save()
        self._model_changed = self._model_combo.currentText() != old_model
        self.accept()

    @property
    def model_changed(self) -> bool:
        return self._model_changed
