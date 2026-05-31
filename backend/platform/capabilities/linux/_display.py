"""Display introspection — reads kscreen-doctor's JSON and returns the
geometry / brightness of the primary output.

Used by both LinuxBrightness (writes brightness to the same output) and
LinuxScreenshot (knows how big "half the screen" is). Cached for ~5 seconds
to avoid hammering kscreen-doctor on every facts() call.
"""

from __future__ import annotations

import json
import subprocess
import time
from dataclasses import dataclass

_KSCREEN_TIMEOUT = 3.0      # kscreen-doctor is fast; bail if it isn't
_CACHE_TTL = 5.0            # facts() can be called many times per turn


@dataclass(frozen=True, slots=True)
class DisplayInfo:
    """Snapshot of the primary output. None fields = unknown/unsupported."""
    output_name: str                 # e.g. "DP-3", "eDP-1"
    width: int                       # current mode width
    height: int                      # current mode height
    brightness_pct: int | None       # 0..100 (from 0..1 float reported by KDE), or None


_cached: tuple[float, DisplayInfo | None] = (0.0, None)


def get_primary_display() -> DisplayInfo | None:
    """Return info for the active "primary" output, or None on failure.

    Primary = the output with ``priority == 1`` (KDE's notion). If absent,
    falls back to the first enabled+connected output.
    """
    global _cached
    now = time.time()
    if now - _cached[0] < _CACHE_TTL and _cached[1] is not None:
        return _cached[1]

    try:
        res = subprocess.run(
            ["kscreen-doctor", "-j"],
            capture_output=True, text=True, timeout=_KSCREEN_TIMEOUT,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if res.returncode != 0 or not res.stdout.strip():
        return None

    try:
        data = json.loads(res.stdout)
    except json.JSONDecodeError:
        return None

    outputs = [o for o in data.get("outputs", [])
               if o.get("enabled") and o.get("connected")]
    if not outputs:
        return None

    primary = next((o for o in outputs if o.get("priority") == 1), outputs[0])
    info = _to_display_info(primary)
    _cached = (now, info)
    return info


def _to_display_info(output: dict) -> DisplayInfo | None:
    """Map a KDE output dict to our DisplayInfo. Returns None if mode is missing."""
    mode_id = output.get("currentModeId")
    mode = next((m for m in output.get("modes", []) if m.get("id") == mode_id), None)
    if not mode:
        return None
    size = mode.get("size") or {}
    w = int(size.get("width") or 0)
    h = int(size.get("height") or 0)
    if w <= 0 or h <= 0:
        return None

    raw_brightness = output.get("brightness")
    brightness_pct: int | None
    if isinstance(raw_brightness, (int, float)):
        # KDE reports brightness as 0.0..1.0 float
        brightness_pct = max(0, min(100, round(float(raw_brightness) * 100)))
    else:
        brightness_pct = None

    return DisplayInfo(
        output_name=str(output.get("name") or ""),
        width=w,
        height=h,
        brightness_pct=brightness_pct,
    )
