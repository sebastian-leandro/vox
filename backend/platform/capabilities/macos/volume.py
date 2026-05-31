"""MacOSVolume — via ``osascript``. No external deps.

AppleScript exposes ``output volume of (get volume settings)`` (0-100 integer)
and ``set volume output volume N`` (also 0-100).
"""

from __future__ import annotations

import subprocess

from backend.consts.schemas import ActionResult
from backend.platform.capabilities.base import VolumeCapability

_TIMEOUT = 5.0


class MacOSVolume(VolumeCapability):
    def get_level(self) -> int | None:
        r = _osascript("output volume of (get volume settings)")
        try:
            return max(0, min(100, int(r.strip()))) if r is not None else None
        except ValueError:
            return None

    def set_level(self, level: int) -> ActionResult:
        level = max(0, min(100, int(level)))
        r = _osascript_run(f"set volume output volume {level}")
        if not r.ok:
            return r
        return ActionResult(ok=True, message=f"Volumen al {level}%")

    def set_delta(self, delta: int) -> ActionResult:
        cur = self.get_level()
        if cur is None:
            return ActionResult(ok=False, message="No pude leer el volumen actual")
        return self.set_level(cur + int(delta))

    def toggle_mute(self) -> ActionResult:
        cur_muted = _osascript("output muted of (get volume settings)")
        if cur_muted is None:
            return ActionResult(ok=False, message="No pude leer el estado de mute")
        new = "false" if cur_muted.strip().lower() == "true" else "true"
        r = _osascript_run(f"set volume {'with' if new == 'true' else 'without'} output muted")
        if not r.ok:
            return r
        return ActionResult(ok=True, message="Mute alternado")


def _osascript(expr: str) -> str | None:
    try:
        res = subprocess.run(["osascript", "-e", expr],
                             capture_output=True, text=True, timeout=_TIMEOUT)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if res.returncode != 0:
        return None
    return res.stdout


def _osascript_run(expr: str) -> ActionResult:
    try:
        res = subprocess.run(["osascript", "-e", expr],
                             capture_output=True, text=True, timeout=_TIMEOUT)
    except FileNotFoundError:
        return ActionResult(ok=False, message="osascript no está disponible")
    except subprocess.TimeoutExpired:
        return ActionResult(ok=False, message=f"osascript timed out ({_TIMEOUT}s)")
    if res.returncode != 0:
        return ActionResult(ok=False, message=(res.stderr or "osascript falló").strip()[:200])
    return ActionResult(ok=True, message="")
