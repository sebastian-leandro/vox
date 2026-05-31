"""LinuxScreenshot — captures via ``spectacle`` (KDE), with ImageMagick
post-processing for region/halves/quarters that spectacle doesn't accept by CLI.

Capture matrix:
- FULL / MONITOR / ACTIVE_WINDOW / INTERACTIVE → spectacle native flag
- TOP/BOTTOM/LEFT/RIGHT_HALF, CENTER_SQUARE, REGION → spectacle ``-f`` + ``magick -crop``

Output: ``~/Pictures/Screenshots/vox-YYYYMMDD-HHMMSS.png``. If ``clipboard=True``,
the resulting PNG is also pushed to wl-clipboard via ``wl-copy --type image/png``.
"""

from __future__ import annotations

import subprocess
import tempfile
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
from backend.platform.capabilities.linux._display import get_primary_display

_SPECTACLE = "spectacle"
_MAGICK = "magick"
_WL_COPY = "wl-copy"

# Generous but bounded — interactive can sit waiting for the user.
_TIMEOUT_BACKGROUND = 30.0
_TIMEOUT_INTERACTIVE = 120.0
_TIMEOUT_CROP = 15.0

_DEFAULT_DIR = Path.home() / "Pictures" / "Screenshots"

# Modes that need a full screenshot first, then a magick crop.
_CROP_MODES: frozenset[ScreenshotMode] = frozenset({
    ScreenshotMode.TOP_HALF,
    ScreenshotMode.BOTTOM_HALF,
    ScreenshotMode.LEFT_HALF,
    ScreenshotMode.RIGHT_HALF,
    ScreenshotMode.CENTER_SQUARE,
    ScreenshotMode.REGION,
})


class LinuxScreenshot(ScreenshotCapability):
    def primary_resolution(self) -> tuple[int, int] | None:
        info = get_primary_display()
        return (info.width, info.height) if info else None

    def take(self, mode: ScreenshotMode,
             region: ScreenshotRegion | None = None,
             clipboard: bool = True,
             delay_ms: int = 0) -> ActionResult:
        out_path = _new_output_path()
        out_path.parent.mkdir(parents=True, exist_ok=True)

        if mode in _CROP_MODES:
            res = self._capture_cropped(out_path, mode, region, delay_ms)
        else:
            res = self._capture_native(out_path, mode, delay_ms)
        if not res.ok:
            return res

        msg = f"Captura guardada: {out_path}"
        if clipboard:
            ok = _push_to_clipboard(out_path)
            msg += " (copiada al portapapeles)" if ok else " (no se pudo copiar al portapapeles)"
        return ActionResult(ok=True, message=msg)

    # --------------------------------------------------------- spectacle native
    def _capture_native(self, out_path: Path, mode: ScreenshotMode, delay_ms: int) -> ActionResult:
        flag = _SPECTACLE_FLAGS.get(mode)
        if flag is None:
            return ActionResult(ok=False, message=f"Modo no soportado en Linux: {mode}")
        argv = [_SPECTACLE, "-b", "-n", flag, "-o", str(out_path)]
        if delay_ms > 0:
            argv += ["-d", str(int(delay_ms))]
        timeout = _TIMEOUT_INTERACTIVE if mode is ScreenshotMode.INTERACTIVE else _TIMEOUT_BACKGROUND
        return _run(argv, timeout=timeout, missing_msg="spectacle no está instalado (paquete: spectacle)")

    # ------------------------------------------------------ full + magick crop
    def _capture_cropped(self, out_path: Path, mode: ScreenshotMode,
                         region: ScreenshotRegion | None, delay_ms: int) -> ActionResult:
        info = get_primary_display()
        if info is None:
            return ActionResult(ok=False, message="No se pudo leer la resolución del monitor (kscreen-doctor)")

        geom = _resolve_geometry(mode, info.width, info.height, region)
        if geom is None:
            return ActionResult(ok=False, message=f"Geometría inválida para modo {mode}")

        # Step 1: capture full screen to a temp file.
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        try:
            if delay_ms > 0:
                time.sleep(delay_ms / 1000.0)
            r = _run([_SPECTACLE, "-b", "-n", "-f", "-o", str(tmp_path)],
                     timeout=_TIMEOUT_BACKGROUND,
                     missing_msg="spectacle no está instalado (paquete: spectacle)")
            if not r.ok:
                return r
            # Step 2: crop with magick.
            x, y, w, h = geom
            r = _run([_MAGICK, str(tmp_path), "-crop", f"{w}x{h}+{x}+{y}", "+repage", str(out_path)],
                     timeout=_TIMEOUT_CROP,
                     missing_msg="magick (ImageMagick) no está instalado")
            return r
        finally:
            try:
                tmp_path.unlink()
            except OSError:
                pass


# ----------------------------------------------------------------- helpers
_SPECTACLE_FLAGS: dict[ScreenshotMode, str] = {
    ScreenshotMode.FULL: "-f",
    ScreenshotMode.MONITOR: "-m",
    ScreenshotMode.ACTIVE_WINDOW: "-a",
    ScreenshotMode.INTERACTIVE: "-r",
}


def _new_output_path() -> Path:
    return _DEFAULT_DIR / f"vox-{datetime.now().strftime('%Y%m%d-%H%M%S')}.png"


def _resolve_geometry(mode: ScreenshotMode, W: int, H: int,
                      region: ScreenshotRegion | None) -> tuple[int, int, int, int] | None:
    """Return (x, y, w, h) for the cropped modes. Coords are screen-space."""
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
    if anchor is ScreenshotAnchor.TOP_LEFT:
        return (0, 0)
    if anchor is ScreenshotAnchor.TOP_RIGHT:
        return (W - w, 0)
    if anchor is ScreenshotAnchor.BOTTOM_LEFT:
        return (0, H - h)
    if anchor is ScreenshotAnchor.BOTTOM_RIGHT:
        return (W - w, H - h)
    # CENTER (default)
    return ((W - w) // 2, (H - h) // 2)


def _run(argv: list[str], *, timeout: float, missing_msg: str) -> ActionResult:
    try:
        res = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return ActionResult(ok=False, message=missing_msg)
    except subprocess.TimeoutExpired:
        return ActionResult(ok=False, message=f"{argv[0]} timed out ({timeout}s)")
    if res.returncode != 0:
        err = (res.stderr or f"{argv[0]} falló").strip()[:300]
        return ActionResult(ok=False, message=err)
    return ActionResult(ok=True, message="")


def _push_to_clipboard(png_path: Path) -> bool:
    """Push a PNG to wl-clipboard. Best-effort: silent failure is OK."""
    try:
        with open(png_path, "rb") as fh:
            subprocess.run([_WL_COPY, "--type", "image/png"],
                           stdin=fh, check=False, timeout=5)
        return True
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return False
