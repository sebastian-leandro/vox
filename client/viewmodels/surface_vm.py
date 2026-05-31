"""SurfaceViewModel — the single morphing surface (Dynamic Island style).

Merges the former PillViewModel + DictationViewModel into one window that is a
tiny dot at rest and expands into the dictation card when active, morphing with
animation. Driven by the QtBridge; the logic is testable, the .qml is presentation.

``mode`` (idle / dictation / loading) is what the QML animates between. The
collapsed dot reflects the live ``SystemState`` (state_changed); the dictation
content comes from the granular signals (same logic the dictation window used).

Fase 2.0a scope: idle ↔ dictation (+ loading). Command mode is Fase 2.0b.
"""

from __future__ import annotations

import time

import numpy as np
from PyQt6.QtCore import QObject, QTimer, pyqtProperty, pyqtSignal, pyqtSlot

from backend.consts import LANGUAGES, SystemState
from client.consts.ui import NUM_BARS
from client.i18n import set_active_language, tr

_AUTOHIDE_READY_MS: int = 30_000
_BARS_TAIL_MS: int = 600

# Collapsed-dot color per system state (mirrors the former pill _STATE_VISUALS,
# QColor(r,g,b,a) re-encoded as #AARRGGBB).
_DOT_COLORS: dict[SystemState, str] = {
    SystemState.IDLE:               "#b4787880",
    SystemState.WAKE_READY:         "#e6007aff",
    SystemState.RECORDING:          "#ebff453a",
    SystemState.TRANSCRIBING:       "#e6ff9f0a",
    SystemState.COMMAND_LISTENING:  "#eb64d2ff",
    SystemState.COMMAND_PROCESSING: "#e6ff9f0a",
    SystemState.SPEAKING:           "#eb34c759",
    SystemState.MODEL_LOADING:      "#c88e8e93",
}
_DOT_FALLBACK = "#b48e8e93"

# Live-state label per system state for the resting pill (reuses the i18n
# ``pill.*`` keys — same set the former standalone pill used).
_PILL_KEYS: dict[SystemState, str] = {
    SystemState.IDLE:               "pill.idle",
    SystemState.WAKE_READY:         "pill.wake_ready",
    SystemState.RECORDING:          "pill.recording",
    SystemState.TRANSCRIBING:       "pill.transcribing",
    SystemState.COMMAND_LISTENING:  "pill.command_listening",
    SystemState.COMMAND_PROCESSING: "pill.command_processing",
    SystemState.SPEAKING:           "pill.speaking",
    SystemState.MODEL_LOADING:      "pill.model_loading",
}


class SurfaceViewModel(QObject):
    changed = pyqtSignal()
    levelsChanged = pyqtSignal()
    openSettingsRequested = pyqtSignal()

    def __init__(self, settings, bridge) -> None:
        super().__init__()
        self._settings = settings
        self._bridge = bridge

        # surface-level
        self._expanded = False          # dictation card showing
        self._loading = False
        self._sys_state = SystemState.IDLE

        # dictation content
        self._status_key = ""
        self._placeholder_key = "window.placeholder.listening"
        self._recording = False
        self._ready = False
        self._elapsed = 0.0
        self._t0 = 0.0
        self._shown = ""
        self._queue = ""
        self._gear_visible = False
        self._hide_gen = 0

        # bars (audio meter)
        self._lvl = [0.0] * NUM_BARS
        self._tgt = [0.0] * NUM_BARS
        self._bars_on = False
        self._bars_tail_gen = 0

        self._tw_tmr = QTimer(self)
        self._tw_tmr.setInterval(20)
        self._tw_tmr.timeout.connect(self._typewriter)
        self._clk_tmr = QTimer(self)
        self._clk_tmr.setInterval(200)
        self._clk_tmr.timeout.connect(self._tick)
        self._bar_tmr = QTimer(self)
        self._bar_tmr.setInterval(30)
        self._bar_tmr.timeout.connect(self._step_bars)

        bridge.state_changed.connect(self._on_state)
        bridge.wake_up.connect(self._on_wake)
        bridge.start_recording.connect(self._on_start)
        bridge.stop_recording.connect(self._on_stop)
        bridge.audio_chunk.connect(self._push_audio)
        bridge.text_chunk.connect(self._append_chunk)
        bridge.final_done.connect(self._set_final)
        bridge.model_loading.connect(self._on_model_loading)
        bridge.model_ready.connect(self._on_model_ready)
        bridge.settings_changed.connect(self._on_settings_changed)
        # Live preview from the settings dialog (pill visibility, ui language)
        # — re-render without any backend reload.
        bridge.preview_changed.connect(self._on_settings_changed)

    # ------------------------------------------------------------------
    # Surface-level properties (drive the morph)
    # ------------------------------------------------------------------
    @pyqtProperty(str, notify=changed)
    def mode(self) -> str:
        if self._loading:
            return "loading"
        if self._expanded:
            return "dictation"
        return "idle"

    @pyqtProperty(bool, notify=changed)
    def surfaceVisible(self) -> bool:
        if self.mode != "idle":
            return True
        # at rest: a minimal dot only if the indicator is enabled AND kept visible
        return self._settings.pill_enabled and self._settings.pill_always_visible

    @pyqtProperty(str, notify=changed)
    def dotColor(self) -> str:
        return _DOT_COLORS.get(self._sys_state, _DOT_FALLBACK)

    @pyqtProperty(str, notify=changed)
    def pillStateText(self) -> str:
        """Resting-pill label: 'Cargando modelo' while loading, otherwise the
        live SystemState label (Listo / Escuchando / Procesando / ...)."""
        if self._loading:
            return tr("pill.model_loading")
        return tr(_PILL_KEYS.get(self._sys_state, "pill.idle"))

    # ------------------------------------------------------------------
    # Dictation-content properties
    # ------------------------------------------------------------------
    @pyqtProperty(str, notify=changed)
    def statusText(self) -> str:
        return tr(self._status_key) if self._status_key else ""

    @pyqtProperty(bool, notify=changed)
    def recording(self) -> bool:
        return self._recording

    @pyqtProperty(bool, notify=changed)
    def ready(self) -> bool:
        return self._ready

    @pyqtProperty(str, notify=changed)
    def timerText(self) -> str:
        if self._recording and self._elapsed > 0:
            m, s = int(self._elapsed) // 60, int(self._elapsed) % 60
            return f"{m}:{s:02d}"
        return ""

    @pyqtProperty(str, notify=changed)
    def configText(self) -> str:
        if self._ready:
            return f"{self._lang_display()} · {self._settings.whisper_model}"
        return ""

    @pyqtProperty(str, notify=changed)
    def shownText(self) -> str:
        return self._shown

    @pyqtProperty(str, notify=changed)
    def placeholder(self) -> str:
        return tr(self._placeholder_key)

    @pyqtProperty(str, notify=changed)
    def headerLabel(self) -> str:
        return tr("window.transcription_label")

    @pyqtProperty(bool, notify=changed)
    def gearVisible(self) -> bool:
        return self._gear_visible

    @pyqtProperty("QVariantList", notify=levelsChanged)
    def levels(self) -> list:
        return list(self._lvl)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _lang_display(self) -> str:
        lang = self._settings.language
        for code, name in LANGUAGES:
            if code == lang:
                return name
        return "Auto"

    def _schedule_hide(self, ms: int) -> None:
        self._hide_gen += 1
        gen = self._hide_gen
        QTimer.singleShot(ms, lambda: self._try_hide(gen))

    def _try_hide(self, gen: int) -> None:
        if gen == self._hide_gen and not self._recording:
            self._expanded = False
            self._ready = False
            self.changed.emit()

    # ------------------------------------------------------------------
    # QtBridge slots
    # ------------------------------------------------------------------
    def _on_state(self, state, details) -> None:  # noqa: ARG002 (details used in 2.0b)
        self._sys_state = state
        self.changed.emit()   # refresh the collapsed-dot color

    def _on_wake(self) -> None:
        self._loading = False
        self._recording = False
        self._ready = True
        self._gear_visible = True
        self._expanded = True
        self._status_key = "window.status.ready"
        self._shown = self._queue = ""
        self._placeholder_key = "window.placeholder.say_start"
        self.changed.emit()
        self._schedule_hide(_AUTOHIDE_READY_MS)

    def _on_start(self) -> None:
        self._loading = False
        self._recording = True
        self._ready = False
        self._gear_visible = False
        self._expanded = True
        self._status_key = "window.status.recording"
        self._t0 = time.monotonic()
        self._elapsed = 0.0
        self._shown = self._queue = ""
        self._placeholder_key = "window.placeholder.listening"
        self._hide_gen += 1  # cancel any pending auto-hide
        self._clk_tmr.start()
        self._set_bars_active(True)
        self.changed.emit()

    def _on_stop(self) -> None:
        self._recording = False
        self._gear_visible = False
        self._status_key = "window.status.processing"
        self._set_bars_active(False)
        self._clk_tmr.stop()
        self.changed.emit()

    def _append_chunk(self, text: str) -> None:
        if not text:
            return
        sep = " " if self._shown or self._queue else ""
        self._queue += sep + text
        if not self._tw_tmr.isActive():
            self._tw_tmr.start()

    def _set_final(self, text: str) -> None:  # noqa: ARG002 — backend already copied it
        self._tw_tmr.stop()
        self._recording = False
        self._ready = False
        self._gear_visible = False
        self._expanded = False
        self._shown = self._queue = ""
        self._hide_gen += 1  # cancel any pending auto-hide
        self.changed.emit()

    def _on_model_loading(self) -> None:
        # mode=="loading" already forces the surface open; don't touch _expanded
        # so a background reload can't collapse an active dictation on _on_model_ready.
        self._loading = True
        self._status_key = "window.status.loading_model"
        self._gear_visible = False
        self.changed.emit()

    def _on_model_ready(self) -> None:
        # Clearing _loading is enough: mode falls back to _expanded, so a reload
        # that happened mid-dictation keeps the card, and an idle reload collapses.
        self._loading = False
        self._status_key = "window.status.ready"
        self._gear_visible = True
        self.changed.emit()

    def _on_settings_changed(self) -> None:
        set_active_language(self._settings.ui_language)
        self.changed.emit()

    # ------------------------------------------------------------------
    # Typewriter + elapsed timer
    # ------------------------------------------------------------------
    def _typewriter(self) -> None:
        if self._queue:
            n = min(3, len(self._queue))
            self._shown += self._queue[:n]
            self._queue = self._queue[n:]
            self.changed.emit()
        else:
            self._tw_tmr.stop()

    def _tick(self) -> None:
        self._elapsed = time.monotonic() - self._t0
        self.changed.emit()

    # ------------------------------------------------------------------
    # Bars — RMS per band + asymmetric attack/decay (mirrors BarVisualizer)
    # ------------------------------------------------------------------
    def _set_bars_active(self, on: bool) -> None:
        self._bars_on = on
        self._bars_tail_gen += 1
        if on:
            self._bar_tmr.start()
        else:
            self._tgt = [0.0] * NUM_BARS
            self._bar_tmr.start()
            gen = self._bars_tail_gen
            QTimer.singleShot(
                _BARS_TAIL_MS,
                lambda: gen == self._bars_tail_gen and not self._bars_on and self._bar_tmr.stop(),
            )

    def _push_audio(self, data) -> None:
        if not self._bars_on or data is None:
            return
        fd = np.abs(np.asarray(data).astype(np.float32)) / 32768.0
        cs = max(1, len(fd) // NUM_BARS)
        for i in range(NUM_BARS):
            s = i * cs
            e = min(s + cs, len(fd))
            if s < len(fd):
                rms = float(np.sqrt(np.mean(fd[s:e] ** 2)))
                self._tgt[i] = min(1.0, rms * 18.0) ** 0.45

    def _step_bars(self) -> None:
        for i in range(NUM_BARS):
            d = self._tgt[i] - self._lvl[i]
            if abs(d) > 0.002:
                self._lvl[i] += d * (0.45 if d > 0 else 0.10)
        self.levelsChanged.emit()

    # ------------------------------------------------------------------
    # Invoked from QML
    # ------------------------------------------------------------------
    @pyqtSlot()
    def requestOpenSettings(self) -> None:
        self.openSettingsRequested.emit()
