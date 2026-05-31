"""MacOSScreenshot — native ``screencapture``.

Unlike Linux+spectacle, ``screencapture`` accepts arbitrary regions directly
via ``-R x,y,w,h``, so no post-processing is required.

Mode mapping:
- FULL / MONITOR              → screencapture <file>
- ACTIVE_WINDOW               → screencapture -W <file>   (interactive window pick)
- INTERACTIVE                 → screencapture -i <file>
- *_HALF / CENTER_SQUARE / REGION → screencapture -R x,y,w,h <file>
"""

from __future__ import annotations

import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

from backend.consts.schemas import ActionResult
from backend.platform.capabilities.base import ScreenshotCapability
from backend.platform.capabilities.common import (
    ScreenshotAnchor,
    ScreenshotMode,
    ScreenshotRegion,
)

_BIN = "screencapture"
_TIMEOUT_BACKGROUND = 30.0
_TIMEOUT_INTERACTIVE = 120.0

_DEFAULT_DIR = Path.home() / "Pictures" / "Screenshots"
_RES_RE = re.compile(r"Resolution:\s*(\d+)\s*x\s*(\d+)")


class MacOSScreenshot(ScreenshotCapability):
    def primary_resolution(self) -> tuple[int, int] | None:
        try:
            res = subprocess.run(
                ["system_profiler", "SPDisplaysDataType"],
                capture_output=True, text=True, timeout=5,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return None
        if res.returncode != 0:
            return None
        m = _RES_RE.search(res.stdout)
        if not m:
            return None
        return (int(m.group(1)), int(m.group(2)))

    def take(self, mode: ScreenshotMode,
             region: ScreenshotRegion | None = None,
             clipboard: bool = True,
             delay_ms: int = 0) -> ActionResult:
        out_path = _DEFAULT_DIR / f"vox-{datetime.now().strftime('%Y%m%d-%H%M%S')}.png"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if delay_ms > 0:
            time.sleep(delay_ms / 1000.0)

        argv = [_BIN, "-x"]                              # -x silent
        timeout = _TIMEOUT_BACKGROUND

        if mode is ScreenshotMode.ACTIVE_WINDOW:
            argv += ["-W"]; timeout = _TIMEOUT_INTERACTIVE
        elif mode is ScreenshotMode.INTERACTIVE:
            argv += ["-i"]; timeout = _TIMEOUT_INTERACTIVE
        elif mode in _CROP_MODES:
            res = self.primary_resolution()
            if res is None:
                return ActionResult(ok=False, message="No pude leer la resolución del monitor")
            geom = _resolve_geometry(mode, res[0], res[1], region)
            if geom is None:
                return ActionResult(ok=False, message=f"Geometría inválida para modo {mode}")
            x, y, w, h = geom
            argv += ["-R", f"{x},{y},{w},{h}"]
        argv += [str(out_path)]

        r = _run(argv, timeout=timeout)
        if not r.ok:
            return r

        msg = f"Captura guardada: {out_path}"
        if clipboard:
            ok = _push_to_clipboard(out_path)
            msg += " (copiada al portapapeles)" if ok else " (no se pudo copiar al portapapeles)"
        return ActionResult(ok=True, message=msg)


_CROP_MODES: frozenset[ScreenshotMode] = frozenset({
    ScreenshotMode.TOP_HALF,
    ScreenshotMode.BOTTOM_HALF,
    ScreenshotMode.LEFT_HALF,
    ScreenshotMode.RIGHT_HALF,
    ScreenshotMode.CENTER_SQUARE,
    ScreenshotMode.REGION,
})


def _resolve_geometry(mode: ScreenshotMode, W: int, H: int,
                      region: ScreenshotRegion | None) -> tuple[int, int, int, int] | None:
    if mode is ScreenshotMode.TOP_HALF:
        return (0, 0, W, H // 2)
    if mode is ScreenshotMode.BOTTOM_HALF:
        return (0, H // 2, W, H - H // 2)
    if mode is ScreenshotMode.LEFT_HALF:
        return (0, 0, W // 2, H)
    if mode is ScreenshotMode.RIGHT_HALF:
        return (W // 2, 0, W - W // 2, H)
    if mode is ScreenshotMode.CENTER_SQUARE:
        s = int(min(W, H) * 0.6)
        return ((W - s) // 2, (H - s) // 2, s, s)
    if mode is ScreenshotMode.REGION:
        if region is None or region.width <= 0 or region.height <= 0:
            return None
        w = min(region.width, W)
        h = min(region.height, H)
        x, y = _anchor_xy(region.anchor, W, H, w, h)
        return (x, y, w, h)
    return None


def _anchor_xy(anchor: ScreenshotAnchor, W: int, H: int, w: int, h: int) -> tuple[int, int]:
    if anchor is ScreenshotAnchor.TOP_LEFT:    return (0, 0)
    if anchor is ScreenshotAnchor.TOP_RIGHT:   return (W - w, 0)
    if anchor is ScreenshotAnchor.BOTTOM_LEFT: return (0, H - h)
    if anchor is ScreenshotAnchor.BOTTOM_RIGHT:return (W - w, H - h)
    return ((W - w) // 2, (H - h) // 2)


def _run(argv: list[str], *, timeout: float) -> ActionResult:
    try:
        res = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return ActionResult(ok=False, message="screencapture no disponible")
    except subprocess.TimeoutExpired:
        return ActionResult(ok=False, message=f"screencapture timed out ({timeout}s)")
    if res.returncode != 0:
        return ActionResult(ok=False, message=(res.stderr or "screencapture falló").strip()[:200])
    return ActionResult(ok=True, message="")


def _push_to_clipboard(png_path: Path) -> bool:
    """AppleScript trick: load the PNG as 'class PNGf' into the clipboard."""
    expr = (
        f'set the clipboard to (read (POSIX file "{png_path}") as «class PNGf»)'
    )
    try:
        res = subprocess.run(["osascript", "-e", expr],
                             capture_output=True, text=True, timeout=5)
        return res.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False
