"""Shared pytest fixtures.

Provides a duck-typed FakePlatform that records side-effects (spawned argv,
volume/brightness calls, screenshot args) instead of touching the OS — so
tools can be exercised end-to-end without GPU, audio sink, or display.

Also exposes a FakeClassifier that pretends to be an IntentClassifier without
hitting Ollama, so graph tests stay deterministic and offline.
"""

from __future__ import annotations

import pytest

from backend.consts.schemas import IntentEnum
from backend.consts.schemas import ActionResult


# ---------------------------------------------------------------- FakeClassifier
class FakeClassifier:
    """Duck-typed IntentClassifier (new API). ``call(messages, tools, tool_choice)``
    returns the same dict the real classifier returns — ``{\"intents\": [...]}``
    — built from the ``intents`` passed at construction.

    ``calls`` records the user-message text from each call so existing graph
    tests that assert on ``classifier.calls == [...]`` keep working."""

    def __init__(self, intents: list[IntentEnum] | None = None,
                 script: list[list[IntentEnum]] | None = None):
        self._intents = intents
        self._script = list(script) if script else None
        self.calls: list[str] = []

    def call(self, messages, tools, tool_choice):
        user_text = next((m["content"] for m in messages if m.get("role") == "user"), "")
        self.calls.append(user_text)
        if self._script is not None:
            next_intents = self._script.pop(0) if self._script else []
        else:
            next_intents = list(self._intents or [])
        if not next_intents:
            return None
        return {"intents": [i.value for i in next_intents]}


@pytest.fixture
def fake_classifier() -> FakeClassifier:
    return FakeClassifier()


# --------------------------------------------------------------- capability fakes
class _FakeVolume:
    """In-memory VolumeCapability stand-in. ``level`` is the simulated state."""

    def __init__(self, level: int = 50):
        self.level = level
        self.calls: list[tuple[str, int | None]] = []
        self.muted = False

    def get_level(self) -> int | None:
        return self.level

    def set_level(self, level: int) -> ActionResult:
        self.calls.append(("set", int(level)))
        self.level = max(0, min(100, int(level)))
        return ActionResult(ok=True, message=f"Volumen al {self.level}%")

    def set_delta(self, delta: int) -> ActionResult:
        self.calls.append(("delta", int(delta)))
        self.level = max(0, min(100, self.level + int(delta)))
        return ActionResult(ok=True, message=f"Volumen {'+' if delta >= 0 else ''}{delta}%")

    def toggle_mute(self) -> ActionResult:
        self.calls.append(("mute_toggle", None))
        self.muted = not self.muted
        return ActionResult(ok=True, message="Mute alternado")

    def facts(self) -> str:
        return f"Volumen actual: {self.level}%."


class _FakeBrightness:
    """In-memory BrightnessCapability stand-in."""

    def __init__(self, level: int = 75):
        self.level = level
        self.calls: list[tuple[str, int]] = []

    def get_level(self) -> int | None:
        return self.level

    def set_level(self, level: int) -> ActionResult:
        self.calls.append(("set", int(level)))
        self.level = max(0, min(100, int(level)))
        return ActionResult(ok=True, message=f"Brillo al {self.level}%")

    def set_delta(self, delta: int) -> ActionResult:
        self.calls.append(("delta", int(delta)))
        self.level = max(0, min(100, self.level + int(delta)))
        return ActionResult(ok=True, message=f"Brillo {'+' if delta >= 0 else ''}{delta}%")

    def facts(self) -> str:
        return f"Brillo actual: {self.level}%."


class _FakeScreenshot:
    """In-memory ScreenshotCapability stand-in. Records every take() call and
    returns a synthetic path without touching disk."""

    def __init__(self, resolution: tuple[int, int] | None = (2560, 1440)):
        self._resolution = resolution
        self.takes: list[dict] = []

    def primary_resolution(self) -> tuple[int, int] | None:
        return self._resolution

    def take(self, mode, region=None, clipboard=True, delay_ms=0) -> ActionResult:
        self.takes.append({
            "mode": mode, "region": region,
            "clipboard": clipboard, "delay_ms": delay_ms,
        })
        return ActionResult(ok=True, message=f"Captura guardada: /tmp/fake-{mode}.png")

    def facts(self) -> str:
        if self._resolution is None:
            return ""
        w, h = self._resolution
        return f"Resolución pantalla principal: {w}x{h}."


# --------------------------------------------------------------------- Platform
class FakePlatform:
    """Duck-typed Platform: records spawned argv, never launches anything.
    Capabilities are in-memory fakes."""
    os_name = "linux"

    def __init__(self) -> None:
        self.spawned: list[tuple[list[str], str]] = []
        self.volume = _FakeVolume()
        self.brightness = _FakeBrightness()
        self.screenshot = _FakeScreenshot()

    def spawn(self, cmd, label=""):
        self.spawned.append((cmd, label))
        return ActionResult(ok=True, message=f"Abriendo {label}")

    def system_info(self) -> str:
        return "Sistema operativo: TestOS\nArquitectura: x86_64"


@pytest.fixture
def fake_platform() -> FakePlatform:
    return FakePlatform()
