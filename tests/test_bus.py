"""Boundary smoke test: EventBus events become the right Qt signals on QtBridge.

Offscreen Qt, no backend, no Ollama. Verifies the agnostic seam — the backend
publishes neutral events, the Qt adapter re-emits them 1:1 — so a future UI swap
stays safe and the contract is pinned.
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QCoreApplication

from backend.bus import EventBus
from client.qt_adapter import QtBridge
from contracts.enums import SystemState

# Signals/slots need a running QCoreApplication object to exist (non-GUI is fine).
_app = QCoreApplication.instance() or QCoreApplication([])


def _wire():
    bus = EventBus()
    bridge = QtBridge()
    bus.subscribe(bridge.on_event)
    return bus, bridge


def test_state_changed_carries_state_and_details():
    bus, bridge = _wire()
    got = []
    bridge.state_changed.connect(lambda s, d: got.append((s, d)))
    bus.emit_state_changed(SystemState.RECORDING, {"text": "hola"})
    assert got == [(SystemState.RECORDING, {"text": "hola"})]


def test_state_changed_defaults_details_to_none():
    bus, bridge = _wire()
    got = []
    bridge.state_changed.connect(lambda s, d: got.append((s, d)))
    bus.emit_state_changed(SystemState.IDLE)
    assert got == [(SystemState.IDLE, None)]


def test_command_result_carries_all_three_fields():
    bus, bridge = _wire()
    got = []
    bridge.command_result.connect(lambda t, ok, m: got.append((t, ok, m)))
    bus.emit_command_result("abrir firefox", True, "Listo")
    assert got == [("abrir firefox", True, "Listo")]


def test_parameterless_events_fire_their_signal():
    bus, bridge = _wire()
    fired = []
    bridge.wake_up.connect(lambda: fired.append("wake"))
    bridge.start_recording.connect(lambda: fired.append("start"))
    bridge.model_ready.connect(lambda: fired.append("ready"))
    bus.emit_wake_up()
    bus.emit_start_recording()
    bus.emit_model_ready()
    assert fired == ["wake", "start", "ready"]


def test_audio_chunk_passes_payload_through():
    bus, bridge = _wire()
    got = []
    bridge.audio_chunk.connect(got.append)
    payload = object()
    bus.emit_audio_chunk(payload)
    assert got == [payload]


def test_publish_with_no_subscribers_is_a_noop():
    EventBus().emit_wake_up()  # must not raise
