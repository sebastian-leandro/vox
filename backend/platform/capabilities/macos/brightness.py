"""MacOSBrightness — via the ``brightness`` binary (``brew install brightness``).

Sintaxis:
    brightness        — print current (0.0..1.0)
    brightness 0.5    — set to 50%
"""

from __future__ import annotations

import subprocess

from backend.consts.schemas import ActionResult
from backend.platform.capabilities.base import BrightnessCapability

_BIN = "brightness"
_TIMEOUT = 3.0


class MacOSBrightness(BrightnessCapability):
    def get_level(self) -> int | None:
        try:
            res = subprocess.run([_BIN, "-l"], capture_output=True, text=True, timeout=_TIMEOUT)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return None
        if res.returncode != 0:
            return None
        # Output includes lines like: "display 0: brightness 0.500000"
        for line in res.stdout.splitlines():
            if "brightness" in line:
                try:
                    frac = float(line.strip().rsplit(" ", 1)[-1])
                    return max(0, min(100, round(frac * 100)))
                except ValueError:
                    continue
        return None

    def set_level(self, level: int) -> ActionResult:
        level = max(0, min(100, int(level)))
        try:
            res = subprocess.run([_BIN, f"{level / 100:.2f}"],
                                 capture_output=True, text=True, timeout=_TIMEOUT)
        except FileNotFoundError:
            return ActionResult(ok=False, message="`brightness` no instalado (brew install brightness)")
        except subprocess.TimeoutExpired:
            return ActionResult(ok=False, message=f"brightness timed out ({_TIMEOUT}s)")
        if res.returncode != 0:
            return ActionResult(ok=False, message=(res.stderr or "brightness falló").strip()[:200])
        return ActionResult(ok=True, message=f"Brillo al {level}%")

    def set_delta(self, delta: int) -> ActionResult:
        cur = self.get_level()
        if cur is None:
            return ActionResult(ok=False, message="No pude leer el brillo actual")
        return self.set_level(cur + int(delta))
