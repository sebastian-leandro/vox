"""Shared dataclasses + enums for capabilities. Pure data, no logic."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ScreenshotMode(StrEnum):
    """High-level screenshot intents the LLM can request.

    Concrete mapping (per-OS) lives in each ScreenshotCapability impl. The LLM
    sees these strings; the OS binary translates them into geometry/flags.
    """
    FULL = "full"                       # entire desktop (all monitors)
    MONITOR = "monitor"                 # the monitor with the cursor / primary
    ACTIVE_WINDOW = "active_window"     # the focused window (compositor decides)
    INTERACTIVE = "interactive"         # user picks the region by mouse
    TOP_HALF = "top_half"               # of the active monitor
    BOTTOM_HALF = "bottom_half"
    LEFT_HALF = "left_half"
    RIGHT_HALF = "right_half"
    CENTER_SQUARE = "center_square"     # square at center; size = min(W,H) * 0.6
    REGION = "region"                   # explicit width/height/anchor — see ScreenshotRegion


class ScreenshotAnchor(StrEnum):
    """How a custom-size region is positioned on the active monitor."""
    CENTER = "center"
    TOP_LEFT = "top_left"
    TOP_RIGHT = "top_right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM_RIGHT = "bottom_right"


@dataclass(frozen=True, slots=True)
class ScreenshotRegion:
    """Explicit region only used when mode == REGION. width/height in pixels,
    anchor on the active monitor."""
    width: int
    height: int
    anchor: ScreenshotAnchor = ScreenshotAnchor.CENTER


# Frozen catalogue — used by the Tool's describe() so the LLM sees the same set.
SCREENSHOT_MODES: tuple[str, ...] = tuple(m.value for m in ScreenshotMode)
