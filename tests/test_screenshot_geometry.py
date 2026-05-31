"""Tests for the screenshot geometry resolver (preset → x,y,w,h).

This is what the LLM never has to calculate: it just emits a mode string;
the capability resolves the rectangle against the real screen size. Test the
Linux resolver because it's the one we ship + can exercise on this box. The
macOS resolver uses an identical algorithm.
"""

from backend.platform.capabilities import ScreenshotAnchor, ScreenshotMode, ScreenshotRegion
from backend.platform.capabilities.linux.screenshot import _resolve_geometry, _anchor_xy


W, H = 2560, 1440


# ----------------------------------------------------------------- presets
def test_top_half():
    assert _resolve_geometry(ScreenshotMode.TOP_HALF, W, H, None) == (0, 0, 2560, 720)


def test_bottom_half_covers_to_screen_bottom():
    """The bottom rectangle must include odd remainder pixels — no missing row."""
    x, y, w, h = _resolve_geometry(ScreenshotMode.BOTTOM_HALF, W, H, None)
    assert y + h == H
    assert (x, w) == (0, W)


def test_left_half_and_right_half_tile_perfectly():
    L = _resolve_geometry(ScreenshotMode.LEFT_HALF, W, H, None)
    R = _resolve_geometry(ScreenshotMode.RIGHT_HALF, W, H, None)
    assert L[2] + R[2] == W
    assert R[0] == L[2]                 # right starts where left ends


def test_center_square_is_centered_and_60pct_of_short_side():
    x, y, w, h = _resolve_geometry(ScreenshotMode.CENTER_SQUARE, W, H, None)
    assert w == h == int(min(W, H) * 0.6)
    # centered: same margin top+bottom, left+right
    assert (W - w) // 2 == x and (H - h) // 2 == y


# ----------------------------------------------------------------- region
def test_region_with_default_center_anchor():
    region = ScreenshotRegion(width=640, height=480)
    x, y, w, h = _resolve_geometry(ScreenshotMode.REGION, W, H, region)
    assert (w, h) == (640, 480)
    assert x == (W - 640) // 2 and y == (H - 480) // 2


def test_region_clamped_to_screen():
    """If the LLM emits width/height larger than the screen, we clip them."""
    region = ScreenshotRegion(width=W + 1000, height=H + 1000)
    x, y, w, h = _resolve_geometry(ScreenshotMode.REGION, W, H, region)
    assert w == W and h == H


def test_region_top_right_anchor():
    region = ScreenshotRegion(width=400, height=300, anchor=ScreenshotAnchor.TOP_RIGHT)
    x, y, w, h = _resolve_geometry(ScreenshotMode.REGION, W, H, region)
    assert x == W - 400 and y == 0


def test_region_bottom_left_anchor():
    region = ScreenshotRegion(width=400, height=300, anchor=ScreenshotAnchor.BOTTOM_LEFT)
    x, y, w, h = _resolve_geometry(ScreenshotMode.REGION, W, H, region)
    assert x == 0 and y == H - 300


def test_region_missing_returns_none():
    assert _resolve_geometry(ScreenshotMode.REGION, W, H, None) is None


def test_region_zero_dimension_returns_none():
    bad = ScreenshotRegion(width=0, height=100)
    assert _resolve_geometry(ScreenshotMode.REGION, W, H, bad) is None


# ------------------------------------------------------ anchor stand-alone
def test_anchor_center_for_full_screen_region():
    # A region the same size as the screen should anchor at (0,0) in every corner
    for anchor in ScreenshotAnchor:
        assert _anchor_xy(anchor, W, H, W, H) == (0, 0)
