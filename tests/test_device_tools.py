"""Tests for VolumeTool / BrightnessTool — schema + arg validation + dispatch
to the platform capability. The capability itself is the in-memory fake from
conftest, so these tests don't touch wpctl/kscreen-doctor."""

from backend.consts.command.tools import ALWAYS_AVAILABLE_TOOLS
from backend.consts.schemas import ToolsEnum
from backend.tools.device.brightness import BrightnessTool
from backend.tools.device.volume import VolumeTool


# ----------------------------------------------------------------- VolumeTool
def test_volume_describe_schema(fake_platform):
    td = VolumeTool(fake_platform).describe()
    assert td.name == "set_volume"
    assert set(td.parameters["properties"]) == {"action", "value"}
    assert set(td.parameters["properties"]["action"]["enum"]) == {"set", "delta", "mute_toggle"}
    assert td.parameters["required"] == ["action"]


def test_volume_rejects_missing_action(fake_platform):
    r = VolumeTool(fake_platform).run({})
    assert not r.ok and "action" in r.message.lower()


def test_volume_rejects_unknown_action(fake_platform):
    r = VolumeTool(fake_platform).run({"action": "explode"})
    assert not r.ok
    assert "set" in r.message and "delta" in r.message


def test_volume_set_dispatches_to_capability(fake_platform):
    r = VolumeTool(fake_platform).run({"action": "set", "value": "30"})
    assert r.ok
    assert fake_platform.volume.calls == [("set", 30)]
    assert fake_platform.volume.level == 30


def test_volume_delta_accepts_negative(fake_platform):
    r = VolumeTool(fake_platform).run({"action": "delta", "value": "-10"})
    assert r.ok
    assert fake_platform.volume.calls == [("delta", -10)]


def test_volume_mute_toggle_ignores_value(fake_platform):
    r = VolumeTool(fake_platform).run({"action": "mute_toggle"})
    assert r.ok
    assert fake_platform.volume.calls == [("mute_toggle", None)]
    assert fake_platform.volume.muted is True


def test_volume_set_without_value_fails(fake_platform):
    r = VolumeTool(fake_platform).run({"action": "set"})
    assert not r.ok and "value" in r.message.lower()


def test_volume_non_integer_value_fails(fake_platform):
    r = VolumeTool(fake_platform).run({"action": "set", "value": "loud"})
    assert not r.ok and "entero" in r.message.lower()


def test_volume_facts_uses_capability(fake_platform):
    fake_platform.volume.level = 42
    assert "42" in VolumeTool(fake_platform).facts()


# ----------------------------------------------------------------- BrightnessTool
def test_brightness_describe_schema(fake_platform):
    td = BrightnessTool(fake_platform).describe()
    assert td.name == "set_brightness"
    assert set(td.parameters["properties"]["action"]["enum"]) == {"set", "delta"}
    assert td.parameters["required"] == ["action", "value"]


def test_brightness_set_dispatches(fake_platform):
    r = BrightnessTool(fake_platform).run({"action": "set", "value": "80"})
    assert r.ok
    assert fake_platform.brightness.calls == [("set", 80)]


def test_brightness_delta_dispatches(fake_platform):
    r = BrightnessTool(fake_platform).run({"action": "delta", "value": "-15"})
    assert r.ok
    assert fake_platform.brightness.calls == [("delta", -15)]


def test_brightness_no_mute_toggle(fake_platform):
    """Brightness mirrors VolumeTool minus mute. mute_toggle must be rejected."""
    r = BrightnessTool(fake_platform).run({"action": "mute_toggle"})
    assert not r.ok


# ---------------------------------------------------- Always-available gating
def test_device_tools_are_not_always_available():
    """Action tools must NEVER end up in ALWAYS_AVAILABLE_TOOLS — that bucket
    is reserved for read-only inspect tools. A regression here would let the
    LLM mute the user while answering an unrelated query."""
    assert ToolsEnum.SET_VOLUME not in ALWAYS_AVAILABLE_TOOLS
    assert ToolsEnum.SET_BRIGHTNESS not in ALWAYS_AVAILABLE_TOOLS
    assert ToolsEnum.SCREENSHOT not in ALWAYS_AVAILABLE_TOOLS
