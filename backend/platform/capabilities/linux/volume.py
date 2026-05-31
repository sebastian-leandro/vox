"""LinuxVolume — PipeWire control via ``wpctl``.

``wpctl`` is shipped with WirePlumber (PipeWire's session manager) and is the
canonical CLI for PipeWire systems (Arch, Fedora, recent Ubuntu/Debian).
"""

from __future__ import annotations

import re
import subprocess

from backend.consts.schemas import ActionResult
from backend.platform.capabilities.base import VolumeCapability

_BIN = "wpctl"
_SINK = "@DEFAULT_AUDIO_SINK@"
_TIMEOUT = 3.0
_LEVEL_RE = re.compile(r"Volume:\s*([0-9]*\.?[0-9]+)")


class LinuxVolume(VolumeCapability):
    def get_level(self) -> int | None:
        try:
            res = subprocess.run([_BIN, "get-volume", _SINK],
                                 capture_output=True, text=True, timeout=_TIMEOUT)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return None
        if res.returncode != 0:
            return None
        m = _LEVEL_RE.search(res.stdout)
        if not m:
            return None
        try:
            return max(0, min(100, round(float(m.group(1)) * 100)))
        except ValueError:
            return None

    def set_level(self, level: int) -> ActionResult:
        level = max(0, min(100, int(level)))
        return self._invoke(["set-volume", _SINK, f"{level / 100:.2f}"],
                            success=f"Volumen al {level}%")

    def set_delta(self, delta: int) -> ActionResult:
        delta = max(-100, min(100, int(delta)))
        sign = "+" if delta >= 0 else "-"
        # wpctl supports relative pct: e.g. "10%+" or "5%-"
        return self._invoke(["set-volume", _SINK, f"{abs(delta)}%{sign}"],
                            success=(f"Volumen {'+' if delta >= 0 else ''}{delta}%"))

    def toggle_mute(self) -> ActionResult:
        return self._invoke(["set-mute", _SINK, "toggle"], success="Mute alternado")

    def _invoke(self, args: list[str], *, success: str) -> ActionResult:
        try:
            res = subprocess.run([_BIN, *args],
                                 capture_output=True, text=True, timeout=_TIMEOUT)
        except FileNotFoundError:
            return ActionResult(ok=False, message="wpctl no está instalado (PipeWire)")
        except subprocess.TimeoutExpired:
            return ActionResult(ok=False, message=f"wpctl timed out ({_TIMEOUT}s)")
        if res.returncode != 0:
            err = (res.stderr or "wpctl falló").strip()[:200]
            return ActionResult(ok=False, message=err)
        # Append the current level so the LLM/user sees the resulting state.
        lvl = self.get_level()
        tail = f" (ahora {lvl}%)" if lvl is not None else ""
        return ActionResult(ok=True, message=success + tail)
