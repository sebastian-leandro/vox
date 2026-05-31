"""SettingsViewModel — preferences logic (working values, save, live-apply,
voice preview) without a display. Avoids the network/GPU-touching paths
(ollamaModels / voices / VRAM poll) so the suite stays deterministic + fast.
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QCoreApplication

from backend.consts.schemas import AIBackend
from client.qt_adapter import QtBridge
from client.viewmodels.settings_vm import SettingsViewModel

_app = QCoreApplication.instance() or QCoreApplication([])


class _FakeSettings:
    def __init__(self):
        self.language = "es"
        self.whisper_model = "medium"
        self.wake_word = "transcription"
        self.agent_model = "qwen3:4b"
        self.classifier_model = "qwen3:1.7b"
        self.ai_backend = AIBackend.LOCAL
        self.command_wake_word = "friday"
        self.tts_enabled = True
        self.tts_voice = "en_GB-cori-high"
        self.ui_language = "es"
        self.pill_enabled = True
        self.pill_always_visible = True
        self.show_notifications = True
        self.saved = False
        self.sets: dict = {}

    def set(self, key, value):
        self.sets[key] = value

    def save(self):
        self.saved = True


def _vm():
    s = _FakeSettings()
    bridge = QtBridge()
    previewed: list[str] = []
    vm = SettingsViewModel(s, bridge, previewed.append)
    return vm, s, bridge, previewed


def test_loads_working_values():
    vm, _, _, _ = _vm()
    assert vm.language == "es"
    assert vm.aiBackend == "local"          # enum → value string
    assert vm.ttsVoice == "en_GB-cori-high"
    assert vm.pillEnabled is True


def test_save_persists_and_emits_settings_changed():
    vm, s, bridge, _ = _vm()
    fired = []
    bridge.settings_changed.connect(lambda: fired.append(1))
    vm.language = "en"
    vm.wakeWord = "Computer"
    vm.commandWakeWord = "Friday"
    vm.save()
    assert s.sets["language"] == "en"
    assert s.sets["wake_word"] == "computer"        # normalized lower
    assert s.sets["command_wake_word"] == "friday"
    assert s.saved is True
    assert fired == [1]                             # backend reload triggered


def test_test_voice_invokes_preview_with_current_voice():
    vm, _, _, previewed = _vm()
    vm.ttsVoice = "es_ES-davefx-medium"
    vm.testVoice()
    assert previewed == ["es_ES-davefx-medium"]


def test_pill_toggle_applies_live_without_persisting():
    vm, s, bridge, _ = _vm()
    fired = []
    bridge.preview_changed.connect(lambda: fired.append(1))
    vm.pillAlwaysVisible = False
    assert s.sets["pill_always_visible"] is False   # written live to settings
    assert s.saved is False                         # but NOT persisted to disk
    assert fired == [1]                             # surface nudged to re-render


def test_cancel_reverts_live_applied_prefs():
    vm, s, _, _ = _vm()
    vm.pillEnabled = False                          # live change
    assert s.sets["pill_enabled"] is False
    vm.cancel()
    assert s.sets["pill_enabled"] is True           # restored to the pre-edit snapshot


def test_option_lists_are_well_formed():
    vm, _, _, _ = _vm()
    assert len(vm.languages) > 0
    assert all("value" in o and "label" in o for o in vm.languages)
    assert {b["value"] for b in vm.aiBackends} == {"local", "openai"}
    assert len(vm.whisperModels) > 0
