"""LinuxBrightness — display brightness via ``kscreen-doctor`` (KDE).

Priority order:
1. ``kscreen-doctor`` — drives the active output's DDC/CI brightness. Works on
   external monitors that report ``Brightness control: supported`` in KDE.
2. ``brightnessctl`` — laptop panel backlight (eDP). Fallback when no kscreen.

Both binaries are optional. ``set_level`` returns a clear error if neither
applies — the LLM surfaces that to the user."""

from __future__ import annotations

import subprocess

from backend.consts.schemas import ActionResult
from backend.platform.capabilities.base import BrightnessCapability
from backend.platform.capabilities.linux._display import get_primary_display

_KSCREEN = "kscreen-doctor"
_BRIGHTNESSCTL = "brightnessctl"
_TIMEOUT = 3.0


class LinuxBrightness(BrightnessCapability):
    def get_level(self) -> int | None:
        info = get_primary_display()
        if info and info.brightness_pct is not None:
            return info.brightness_pct
        return self._get_via_brightnessctl()

    def set_level(self, level: int) -> ActionResult:
        level = max(0, min(100, int(level)))
        info = get_primary_display()
        if info is not None:
            r = self._kscreen(f"output.{info.output_name}.brightness.{level}")
            if r.ok:
                return ActionResult(ok=True, message=f"Brillo al {level}% ({info.output_name})")
        # Fall through to brightnessctl ONLY if it controls a real display
        # backlight (laptop panel). brightnessctl on a desktop with no eDP
        # reports max=1 = keyboard LED — setting 75% of that does nothing
        # visible, but the binary returns success, so we'd lie to the user.
        if not _brightnessctl_controls_a_display():
            return ActionResult(ok=False, message=(
                "No se pudo cambiar el brillo del monitor "
                "(kscreen-doctor no respondió y brightnessctl apunta al LED del teclado)."
            ))
        r = self._brightnessctl(["set", f"{level}%"])
        if r.ok:
            return ActionResult(ok=True, message=f"Brillo al {level}% (backlight)")
        return r

    def set_delta(self, delta: int) -> ActionResult:
        # KDE's kscreen-doctor doesn't expose a relative setter, so we compose:
        # read current level via get_level(), apply delta, set_level.
        current = self.get_level()
        if current is None:
            # Last-resort: brightnessctl supports relative via "5%+" / "5%-"
            sign = "+" if delta >= 0 else "-"
            return self._brightnessctl(["set", f"{abs(delta)}%{sign}"])
        return self.set_level(current + delta)

    # ------------------------------------------------------------- backends
    def _kscreen(self, expr: str) -> ActionResult:
        try:
            res = subprocess.run([_KSCREEN, expr],
                                 capture_output=True, text=True, timeout=_TIMEOUT)
        except FileNotFoundError:
            return ActionResult(ok=False, message="kscreen-doctor no está instalado")
        except subprocess.TimeoutExpired:
            return ActionResult(ok=False, message=f"kscreen-doctor timed out ({_TIMEOUT}s)")
        if res.returncode != 0:
            return ActionResult(ok=False, message=(res.stderr or "kscreen-doctor falló").strip()[:200])
        return ActionResult(ok=True, message="")

    def _brightnessctl(self, args: list[str]) -> ActionResult:
        try:
            res = subprocess.run([_BRIGHTNESSCTL, *args],
                                 capture_output=True, text=True, timeout=_TIMEOUT)
        except FileNotFoundError:
            return ActionResult(ok=False, message="brightnessctl no está instalado y el monitor no soporta brillo por KDE")
        except subprocess.TimeoutExpired:
            return ActionResult(ok=False, message=f"brightnessctl timed out ({_TIMEOUT}s)")
        if res.returncode != 0:
            return ActionResult(ok=False, message=(res.stderr or "brightnessctl falló").strip()[:200])
        return ActionResult(ok=True, message="Brillo actualizado")

    def _get_via_brightnessctl(self) -> int | None:
        try:
            cur = subprocess.run([_BRIGHTNESSCTL, "get"],
                                 capture_output=True, text=True, timeout=_TIMEOUT)
            mx = subprocess.run([_BRIGHTNESSCTL, "max"],
                                capture_output=True, text=True, timeout=_TIMEOUT)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return None
        if cur.returncode != 0 or mx.returncode != 0:
            return None
        try:
            c, m = int(cur.stdout.strip()), int(mx.stdout.strip())
            if m <= 0:
                return None
            # brightnessctl on this machine reports keyboard LED (max=1) — useless
            # as a "display brightness". Treat sub-2 as not-a-display.
            if m < 2:
                return None
            return max(0, min(100, round(c / m * 100)))
        except ValueError:
            return None


def _brightnessctl_controls_a_display() -> bool:
    """Return True only when the default brightnessctl device is a real display
    backlight (max ≥ 2). Used to gate the fallback path so we never claim
    success after writing to the keyboard LED."""
    try:
        mx = subprocess.run([_BRIGHTNESSCTL, "max"],
                            capture_output=True, text=True, timeout=_TIMEOUT)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False
    if mx.returncode != 0:
        return False
    try:
        return int(mx.stdout.strip()) >= 2
    except ValueError:
        return False
