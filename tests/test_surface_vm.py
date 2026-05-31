"""SurfaceViewModel — the morphing surface's logic (mode, collapsed dot,
dictation content) without a display. The morph animation is validated visually.
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PyQt6.QtCore import QCoreApplication

from backend.consts import SystemState
from client.i18n import LABELS, set_active_language
from client.qt_adapter import QtBridge
from client.viewmodels.surface_vm import SurfaceViewModel

_app = QCoreApplication.instance() or QCoreApplication([])


class _FakeSettings:
    def __init__(self, always_visible=True, enabled=True):
        self.language = "es"
        self.whisper_model = "medium"
        self.ui_language = "es"
        self.pill_always_visible = always_visible
        self.pill_enabled = enabled


def _vm(**kw):
    bridge = QtBridge()
    vm = SurfaceViewModel(_FakeSettings(**kw), bridge)
    return vm, bridge


# ---- mode (the morph driver) ----
def test_mode_starts_idle():
    vm, _ = _vm()
    assert vm.mode == "idle"


def test_wake_enters_dictation_mode():
    vm, bridge = _vm()
    bridge.wake_up.emit()
    assert vm.mode == "dictation"


def test_recording_is_dictation_mode():
    vm, bridge = _vm()
    bridge.start_recording.emit()
    assert vm.mode == "dictation"


def test_model_loading_is_loading_mode():
    vm, bridge = _vm()
    bridge.model_loading.emit()
    assert vm.mode == "loading"
    bridge.model_ready.emit()
    assert vm.mode == "idle"


# ---- collapsed visibility (Dynamic Island resting behavior) ----
def test_idle_hidden_when_not_always_visible():
    vm, bridge = _vm(always_visible=False)
    assert vm.mode == "idle"
    assert vm.surfaceVisible is False


def test_idle_shows_dot_when_always_visible():
    vm, bridge = _vm(always_visible=True)
    assert vm.surfaceVisible is True   # the minimal pill


def test_active_always_visible_regardless_of_setting():
    vm, bridge = _vm(always_visible=False)
    bridge.start_recording.emit()
    assert vm.surfaceVisible is True


# ---- collapsed dot color tracks SystemState ----
def test_dot_color_follows_system_state():
    vm, bridge = _vm()
    bridge.state_changed.emit(SystemState.RECORDING, None)
    assert vm.dotColor == "#ebff453a"
    bridge.state_changed.emit(SystemState.SPEAKING, None)
    assert vm.dotColor == "#eb34c759"


# ---- resting-pill live state text (Estado vivo) ----
def test_pill_state_text_idle():
    set_active_language("es")
    vm, _ = _vm()
    assert vm.pillStateText == LABELS["es"]["pill.idle"]


def test_pill_state_text_follows_system_state():
    set_active_language("es")
    vm, bridge = _vm()
    bridge.state_changed.emit(SystemState.COMMAND_LISTENING, None)
    assert vm.pillStateText == LABELS["es"]["pill.command_listening"]
    bridge.state_changed.emit(SystemState.SPEAKING, None)
    assert vm.pillStateText == LABELS["es"]["pill.speaking"]


def test_pill_state_text_loading_overrides_state():
    set_active_language("es")
    vm, bridge = _vm()
    bridge.model_loading.emit()
    assert vm.pillStateText == LABELS["es"]["pill.model_loading"]


# ---- dictation content carried over (same contract as the old window) ----
def test_recording_status_text():
    set_active_language("es")
    vm, bridge = _vm()
    bridge.start_recording.emit()
    assert vm.statusText == LABELS["es"]["window.status.recording"]


def test_typewriter_reveals_queued_text():
    vm, bridge = _vm()
    bridge.text_chunk.emit("hola")
    for _ in range(10):
        vm._typewriter()
    assert vm.shownText == "hola"


# ---- final_done collapses straight back to the resting pill (no lingering card) ----
def test_final_done_collapses_to_idle():
    vm, bridge = _vm()
    bridge.start_recording.emit()
    assert vm.mode == "dictation"
    bridge.final_done.emit("texto final")
    # Backend already copied to clipboard; the surface must NOT linger on a
    # "done + copy" card — it collapses immediately to the small pill.
    assert vm.mode == "idle"
    assert vm.shownText == ""


def test_bars_rise_toward_loud_audio():
    vm, bridge = _vm()
    bridge.start_recording.emit()
    vm._push_audio(np.full(1600, 8000, dtype=np.int16))
    before = list(vm.levels)
    vm._step_bars()
    assert any(b > a for a, b in zip(before, vm.levels))


def test_levels_returns_defensive_copy():
    vm, _ = _vm()
    assert vm.levels is not vm.levels


# ---- review fixes ----
def test_disabled_pill_hides_resting_dot_even_if_always_visible():
    vm, _ = _vm(enabled=False, always_visible=True)
    assert vm.surfaceVisible is False   # pill_enabled off → no resting pill


def test_model_ready_does_not_collapse_active_dictation():
    vm, bridge = _vm()
    bridge.wake_up.emit()               # dictation expanded
    bridge.model_loading.emit()
    assert vm.mode == "loading"
    bridge.model_ready.emit()
    assert vm.mode == "dictation"       # falls back to the still-expanded dictation


def test_loading_cleared_on_activity():
    vm, bridge = _vm()
    bridge.model_loading.emit()
    assert vm.mode == "loading"
    bridge.start_recording.emit()
    assert vm.mode == "dictation"       # activity ends loading, no stuck-expanded
