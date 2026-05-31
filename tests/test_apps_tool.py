"""AppsTool + Tools dispatcher. The allowlist boundary is enforced here."""

from backend.consts.schemas import ToolsEnum
from backend.tools.apps import AppsTool
from backend.tools.profiles import Profile
from backend.tools.tools import Tools


def test_opens_known_app(fake_platform):
    result = AppsTool(fake_platform).run({"app": "firefox"})
    assert result.ok
    assert fake_platform.spawned == [(["firefox"], "Firefox")]


def test_rejects_unknown_app(fake_platform):
    result = AppsTool(fake_platform).run({"app": "rm_rf_everything"})
    assert not result.ok
    assert fake_platform.spawned == []   # allowlist held — nothing launched


def test_resolves_profile_via_detection(fake_platform, monkeypatch):
    # Spoken "data for sales" must fuzzy-match detected "data4sales" → its dir.
    monkeypatch.setattr("backend.tools.apps.detect_profiles", lambda key: [
        Profile("data4sales", "Profile 1"), Profile("Work", "Default"),
    ])
    AppsTool(fake_platform).run({"app": "vivaldi", "profile": "data for sales"})
    assert fake_platform.spawned[0][0] == ["vivaldi", "--profile-directory=Profile 1"]


def test_unknown_profile_opens_without_it(fake_platform, monkeypatch):
    monkeypatch.setattr("backend.tools.apps.detect_profiles", lambda key: [Profile("Work", "Default")])
    result = AppsTool(fake_platform).run({"app": "vivaldi", "profile": "marketing"})
    assert fake_platform.spawned[0][0] == ["vivaldi"]   # no garbled argument
    assert result.ok


def test_tools_dispatches_to_apps(fake_platform):
    result = Tools(fake_platform).run(ToolsEnum.OPEN_APP, {"app": "firefox"})
    assert result.ok
    assert fake_platform.spawned[0][0] == ["firefox"]


def test_apps_tool_describe_schema(fake_platform):
    spec = AppsTool(fake_platform).describe()
    assert spec.name == "open_app"
    props = spec.parameters["properties"]
    assert "app" in props and "profile" in props
    assert "firefox" in props["app"]["enum"]   # allowlist baked into the schema
    assert spec.parameters["required"] == ["app"]


def test_tools_definitions_catalogue(fake_platform):
    tools = Tools(fake_platform)
    assert any(d.name == "open_app" for d in tools.definitions())
    # Gating narrows the intent-dependent tools but always merges system tools
    # (ALWAYS_AVAILABLE_TOOLS) so the LLM can inspect the system on any turn.
    gated_names = [d.name for d in tools.definitions((ToolsEnum.OPEN_APP,))]
    assert "open_app" in gated_names                 # explicitly requested
    assert "grep" in gated_names                     # always-available, merged in
