"""Capability ABCs — typed contracts each OS implements.

Tools never call OS binaries directly; they call ``platform.<capability>.<method>``.
Each method returns an :class:`ActionResult` so tools can surface failure
uniformly (timeout, binary missing, permission denied, etc.)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from backend.consts.schemas import ActionResult
from backend.platform.capabilities.common import ScreenshotMode, ScreenshotRegion


# ----------------------------------------------------------------- Volume
class VolumeCapability(ABC):
    """Audio output level + mute. Levels are integers in 0..100."""

    @abstractmethod
    def get_level(self) -> int | None:
        """Current level (0-100), or None if the sink can't be queried."""

    @abstractmethod
    def set_level(self, level: int) -> ActionResult:
        """Set absolute level. Caller is responsible for clamping; impl re-clamps too."""

    @abstractmethod
    def set_delta(self, delta: int) -> ActionResult:
        """Adjust level by +/- delta percentage points. Clamped to 0..100."""

    @abstractmethod
    def toggle_mute(self) -> ActionResult:
        """Flip mute on the default sink."""

    def facts(self) -> str:
        """Snapshot for the LLM (current level, mute state). Empty when N/A."""
        level = self.get_level()
        return f"Volumen actual: {level}%." if level is not None else ""


# -------------------------------------------------------------- Brightness
class BrightnessCapability(ABC):
    """Display brightness. Levels are integers in 0..100.

    On Linux+KDE the impl drives the active output via kscreen-doctor; on macOS
    via the `brightness` binary. Both fail gracefully if unsupported (e.g. no
    DDC/CI on the monitor)."""

    @abstractmethod
    def get_level(self) -> int | None: ...

    @abstractmethod
    def set_level(self, level: int) -> ActionResult: ...

    @abstractmethod
    def set_delta(self, delta: int) -> ActionResult: ...

    def facts(self) -> str:
        level = self.get_level()
        return f"Brillo actual: {level}%." if level is not None else ""


# -------------------------------------------------------------- Screenshot
class ScreenshotCapability(ABC):
    """Capture the screen / a region / a window into a PNG file.

    `mode` decides what to capture. `region` is only consulted for
    ``ScreenshotMode.REGION``. The impl handles geometry resolution from the
    primary monitor; the LLM only emits high-level intents."""

    @abstractmethod
    def take(self, mode: ScreenshotMode,
             region: ScreenshotRegion | None = None,
             clipboard: bool = True,
             delay_ms: int = 0) -> ActionResult:
        """Capture and save under ``~/Pictures/Screenshots/vox-<ts>.png``.

        Returns ActionResult.message containing the saved path on success."""

    @abstractmethod
    def primary_resolution(self) -> tuple[int, int] | None:
        """``(width, height)`` of the primary monitor, or None if unknown."""

    def facts(self) -> str:
        res = self.primary_resolution()
        if res is None:
            return ""
        w, h = res
        return f"Resolución pantalla principal: {w}x{h}."
