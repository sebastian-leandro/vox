"""SettingsViewModel — preferences logic for the QML settings dialog.

Holds editable *working copies* of every setting (bound two-way to the QML
controls), the option lists for the combos, and a live VRAM readout. Saving
pushes the working values into the SettingsManager (persist + backend reload via
``bridge.settings_changed``); the pill-visibility toggles ALSO apply live (a
``bridge.preview_changed`` the surface re-renders on) so the user sees the effect
before saving — Cancel restores the pre-edit state.

The VM never imports Qt-less backend audio directly: the "test voice" button
calls an injected ``preview_fn`` so the client stays a thin caller.
"""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

from backend.consts import LANGUAGES, WHISPER_MODELS
from backend.consts.schemas import AIBackend
from client.i18n import UI_LANGUAGES, set_active_language, tr
from client.utils.models_catalog import DEFAULT_OLLAMA_MODELS, list_ollama_models
from client.utils.voices import display_label as voice_display, list_voices
from client.utils.vram import estimate_vram_load, read_vram, vram_gb_for_model

_VRAM_POLL_MS = 2000
_BACKEND_LABELS = {AIBackend.LOCAL: "Local (Ollama)", AIBackend.OPENAI: "OpenAI (cloud)"}


def _with_vram(name: str) -> str:
    gb = vram_gb_for_model(name)
    return f"{name} — ~{gb:.1f} GB" if gb is not None else name


class SettingsViewModel(QObject):
    changed = pyqtSignal()
    vramChanged = pyqtSignal()

    def __init__(self, settings, bridge, preview_fn: Callable[[str], None] | None = None) -> None:
        super().__init__()
        self._settings = settings
        self._bridge = bridge
        self._preview_fn = preview_fn

        # Working copies — edited freely, committed only on save().
        self._language = settings.language
        self._whisper_model = settings.whisper_model
        self._wake_word = settings.wake_word
        self._agent_model = settings.agent_model
        self._classifier_model = settings.classifier_model
        self._ai_backend = settings.ai_backend.value
        self._command_wake_word = settings.command_wake_word
        self._tts_enabled = settings.tts_enabled
        self._tts_voice = settings.tts_voice
        self._ui_language = settings.ui_language
        self._pill_enabled = settings.pill_enabled
        self._pill_always_visible = settings.pill_always_visible
        self._show_notifications = settings.show_notifications

        # Snapshot of the live-applied prefs so Cancel can revert them.
        self._snapshot = {
            "pill_enabled": settings.pill_enabled,
            "pill_always_visible": settings.pill_always_visible,
        }

        # VRAM live readout
        self._vram_has_gpu = False
        self._vram_percent = 0
        self._vram_free = ""
        self._vram_est = ""
        self._vram_tmr = QTimer(self)
        self._vram_tmr.setInterval(_VRAM_POLL_MS)
        self._vram_tmr.timeout.connect(self._refresh_vram)

    # ------------------------------------------------------------ i18n helper
    @pyqtSlot(str, result=str)
    def label(self, key: str) -> str:
        """Translate a label key. Evaluated at load; ui language applies on save."""
        return tr(key)

    # ------------------------------------------------------------ option lists
    @pyqtProperty("QVariantList", constant=True)
    def languages(self) -> list:
        return [{"value": code, "label": name} for code, name in LANGUAGES]

    @pyqtProperty("QVariantList", constant=True)
    def whisperModels(self) -> list:
        return [{"value": m, "label": _with_vram(m)} for m in WHISPER_MODELS]

    @pyqtProperty("QVariantList", constant=True)
    def ollamaModels(self) -> list:
        installed = set(list_ollama_models())
        ordered = sorted(installed) + [m for m in DEFAULT_OLLAMA_MODELS if m not in installed]
        return [{"value": m, "label": _with_vram(m)} for m in ordered]

    @pyqtProperty("QVariantList", constant=True)
    def voices(self) -> list:
        return [{"value": v, "label": voice_display(v)} for v in list_voices()]

    @pyqtProperty("QVariantList", constant=True)
    def aiBackends(self) -> list:
        return [{"value": b.value, "label": _BACKEND_LABELS.get(b, b.value)} for b in AIBackend]

    @pyqtProperty("QVariantList", constant=True)
    def uiLanguages(self) -> list:
        return [{"value": code, "label": name} for code, name in UI_LANGUAGES]

    # --------------------------------------------------------- editable fields
    @pyqtProperty(str, notify=changed)
    def language(self) -> str:
        return self._language

    @language.setter
    def language(self, v: str) -> None:
        self._language = v
        self.changed.emit()

    @pyqtProperty(str, notify=changed)
    def whisperModel(self) -> str:
        return self._whisper_model

    @whisperModel.setter
    def whisperModel(self, v: str) -> None:
        self._whisper_model = v
        self.changed.emit()
        self._refresh_vram()  # whisper size affects the estimate

    @pyqtProperty(str, notify=changed)
    def wakeWord(self) -> str:
        return self._wake_word

    @wakeWord.setter
    def wakeWord(self, v: str) -> None:
        self._wake_word = v
        self.changed.emit()

    @pyqtProperty(str, notify=changed)
    def agentModel(self) -> str:
        return self._agent_model

    @agentModel.setter
    def agentModel(self, v: str) -> None:
        self._agent_model = v
        self.changed.emit()
        self._refresh_vram()

    @pyqtProperty(str, notify=changed)
    def classifierModel(self) -> str:
        return self._classifier_model

    @classifierModel.setter
    def classifierModel(self, v: str) -> None:
        self._classifier_model = v
        self.changed.emit()
        self._refresh_vram()

    @pyqtProperty(str, notify=changed)
    def aiBackend(self) -> str:
        return self._ai_backend

    @aiBackend.setter
    def aiBackend(self, v: str) -> None:
        self._ai_backend = v
        self.changed.emit()

    @pyqtProperty(str, notify=changed)
    def commandWakeWord(self) -> str:
        return self._command_wake_word

    @commandWakeWord.setter
    def commandWakeWord(self, v: str) -> None:
        self._command_wake_word = v
        self.changed.emit()

    @pyqtProperty(bool, notify=changed)
    def ttsEnabled(self) -> bool:
        return self._tts_enabled

    @ttsEnabled.setter
    def ttsEnabled(self, v: bool) -> None:
        self._tts_enabled = v
        self.changed.emit()
        self._refresh_vram()

    @pyqtProperty(str, notify=changed)
    def ttsVoice(self) -> str:
        return self._tts_voice

    @ttsVoice.setter
    def ttsVoice(self, v: str) -> None:
        self._tts_voice = v
        self.changed.emit()

    @pyqtProperty(str, notify=changed)
    def uiLanguage(self) -> str:
        return self._ui_language

    @uiLanguage.setter
    def uiLanguage(self, v: str) -> None:
        self._ui_language = v
        self.changed.emit()

    # ---- live-applied prefs: write-through to the surface (no backend reload) ----
    @pyqtProperty(bool, notify=changed)
    def pillEnabled(self) -> bool:
        return self._pill_enabled

    @pillEnabled.setter
    def pillEnabled(self, v: bool) -> None:
        self._pill_enabled = v
        self._apply_live("pill_enabled", v)

    @pyqtProperty(bool, notify=changed)
    def pillAlwaysVisible(self) -> bool:
        return self._pill_always_visible

    @pillAlwaysVisible.setter
    def pillAlwaysVisible(self, v: bool) -> None:
        self._pill_always_visible = v
        self._apply_live("pill_always_visible", v)

    @pyqtProperty(bool, notify=changed)
    def showNotifications(self) -> bool:
        return self._show_notifications

    @showNotifications.setter
    def showNotifications(self, v: bool) -> None:
        self._show_notifications = v
        self.changed.emit()

    def _apply_live(self, key: str, value: bool) -> None:
        """Write a visual pref into the live settings + nudge the surface to
        re-render, WITHOUT persisting — Cancel reverts via the snapshot."""
        self._settings.set(key, value)
        self.changed.emit()
        self._bridge.preview_changed.emit()

    # ------------------------------------------------------------ VRAM readout
    @pyqtProperty(bool, notify=vramChanged)
    def vramHasGpu(self) -> bool:
        return self._vram_has_gpu

    @pyqtProperty(int, notify=vramChanged)
    def vramPercent(self) -> int:
        return self._vram_percent

    @pyqtProperty(str, notify=vramChanged)
    def vramFreeText(self) -> str:
        return self._vram_free

    @pyqtProperty(str, notify=vramChanged)
    def vramEstText(self) -> str:
        return self._vram_est

    def _refresh_vram(self) -> None:
        snap = read_vram()
        self._vram_has_gpu = snap is not None
        if snap is not None:
            self._vram_percent = int(round((snap.used_gb / snap.total_gb) * 100)) if snap.total_gb else 0
            self._vram_free = tr("settings.vram.free_of_total",
                                 free=f"{snap.free_gb:.1f}", total=f"{snap.total_gb:.1f}")
            est, _ = estimate_vram_load(
                agent_model=self._agent_model, classifier_model=self._classifier_model,
                whisper_model=self._whisper_model, tts_enabled=self._tts_enabled,
            )
            self._vram_est = tr("settings.vram.estimated_load", est=f"{est:.1f}")
        self.vramChanged.emit()

    # ------------------------------------------------------------ lifecycle
    def start(self) -> None:
        """Begin the VRAM poll (called when the dialog opens)."""
        self._refresh_vram()
        if self._vram_has_gpu:
            self._vram_tmr.start()

    def stop(self) -> None:
        self._vram_tmr.stop()

    # ------------------------------------------------------------ actions (QML)
    @pyqtSlot()
    def testVoice(self) -> None:
        if self._preview_fn is not None:
            self._preview_fn(self._tts_voice)

    @pyqtSlot()
    def save(self) -> None:
        s = self._settings
        s.set("language", self._language)
        s.set("whisper_model", self._whisper_model)
        if self._wake_word.strip():
            s.set("wake_word", self._wake_word.strip().lower())
        s.set("agent_model", self._agent_model.strip())
        s.set("classifier_model", self._classifier_model.strip())
        s.set("ai_backend", self._ai_backend)
        if self._command_wake_word.strip():
            s.set("command_wake_word", self._command_wake_word.strip().lower())
        s.set("tts_enabled", self._tts_enabled)
        s.set("tts_voice", self._tts_voice.strip() or "en_GB-cori-high")
        s.set("ui_language", self._ui_language or "es")
        s.set("pill_enabled", self._pill_enabled)
        s.set("pill_always_visible", self._pill_always_visible)
        s.set("show_notifications", self._show_notifications)
        s.save()
        set_active_language(self._ui_language or "es")
        self._bridge.settings_changed.emit()  # backend reload (grammar/model) + surface

    @pyqtSlot()
    def cancel(self) -> None:
        """Revert the live-applied visual prefs (Save was not clicked)."""
        for key, value in self._snapshot.items():
            self._settings.set(key, value)
        self._bridge.preview_changed.emit()
