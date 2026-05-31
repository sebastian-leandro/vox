"""Tests for ScreenshotTool — schema, mode validation, region geometry."""

from backend.platform.capabilities import ScreenshotAnchor, ScreenshotMode
from backend.tools.media.screenshot import ScreenshotTool


def test_screenshot_describe_schema(fake_platform):
    td = ScreenshotTool(fake_platform).describe()
    assert td.name == "screenshot"
    props = td.parameters["properties"]
    assert "mode" in props and "width" in props and "height" in props
    assert "anchor" in props and "clipboard" in props
    assert td.parameters["required"] == ["mode"]
    # The enum must include every defined mode
    declared = set(props["mode"]["enum"])
    assert {"full", "monitor", "active_window", "interactive",
            "top_half", "bottom_half", "left_half", "right_half",
            "center_square", "region"} <= declared


def test_screenshot_rejects_unknown_mode(fake_platform):
    r = ScreenshotTool(fake_platform).run({"mode": "diagonal"})
    assert not r.ok and "mode" in r.message.lower()


def test_screenshot_simple_mode_dispatches(fake_platform):
    r = ScreenshotTool(fake_platform).run({"mode": "full"})
    assert r.ok
    take = fake_platform.screenshot.takes[-1]
    assert take["mode"] == ScreenshotMode.FULL
    assert take["region"] is None
    assert take["clipboard"] is True            # default
    assert take["delay_ms"] == 0


def test_screenshot_region_requires_width_height(fake_platform):
    r = ScreenshotTool(fake_platform).run({"mode": "region"})
    assert not r.ok and "width" in r.message.lower()


def test_screenshot_region_passes_dimensions(fake_platform):
    r = ScreenshotTool(fake_platform).run({
        "mode": "region", "width": "640", "height": "480",
    })
    assert r.ok
    region = fake_platform.screenshot.takes[-1]["region"]
    assert region.width == 640 and region.height == 480
    assert region.anchor is ScreenshotAnchor.CENTER       # default


def test_screenshot_region_rejects_invalid_anchor(fake_platform):
    r = ScreenshotTool(fake_platform).run({
        "mode": "region", "width": "100", "height": "100", "anchor": "diagonal",
    })
    assert not r.ok and "anchor" in r.message.lower()


def test_screenshot_region_with_anchor(fake_platform):
    r = ScreenshotTool(fake_platform).run({
        "mode": "region", "width": "300", "height": "200", "anchor": "top_right",
    })
    assert r.ok
    region = fake_platform.screenshot.takes[-1]["region"]
    assert region.anchor is ScreenshotAnchor.TOP_RIGHT


def test_screenshot_region_rejects_zero_dimensions(fake_platform):
    r = ScreenshotTool(fake_platform).run({
        "mode": "region", "width": "0", "height": "100",
    })
    assert not r.ok


def test_screenshot_clipboard_false(fake_platform):
    ScreenshotTool(fake_platform).run({"mode": "monitor", "clipboard": "false"})
    assert fake_platform.screenshot.takes[-1]["clipboard"] is False


def test_screenshot_delay_ms_pass_through(fake_platform):
    ScreenshotTool(fake_platform).run({"mode": "full", "delay_ms": "1500"})
    assert fake_platform.screenshot.takes[-1]["delay_ms"] == 1500


def test_screenshot_facts_includes_resolution(fake_platform):
    facts = ScreenshotTool(fake_platform).facts()
    assert "2560x1440" in facts


def test_screenshot_facts_empty_when_unknown(fake_platform):
    fake_platform.screenshot._resolution = None
    assert ScreenshotTool(fake_platform).facts() == ""
