"""System tools: GrepTool's allowlist + safe argv, and the always-available
merge inside the Tools dispatcher."""

from pathlib import Path

from backend.consts.schemas import ToolsEnum
from backend.tools.system.find import FindTool
from backend.tools.system.grep import GrepTool
from backend.tools.system.list_processes import ListProcessesTool
from backend.tools.system.safe_path import resolve_safe_path
from backend.tools.system.which import WhichTool
from backend.tools.tools import Tools


# ----------------------------------------------------------- safe_path allowlist
def test_resolve_safe_path_accepts_home():
    assert resolve_safe_path(str(Path.home())) == Path.home().resolve()


def test_resolve_safe_path_rejects_root_dirs():
    assert resolve_safe_path("/etc") is None
    assert resolve_safe_path("/") is None


def test_resolve_safe_path_accepts_home_aliases():
    home = Path.home().resolve()
    # what the LLM tends to emit when it means "my home"
    assert resolve_safe_path("") == home
    assert resolve_safe_path(".") == home
    assert resolve_safe_path("~") == home
    assert resolve_safe_path("$HOME") == home
    assert resolve_safe_path("${HOME}") == home


def test_resolve_safe_path_expands_tilde_and_env_vars():
    home = Path.home().resolve()
    assert resolve_safe_path("~/Documents") == home / "Documents"
    assert resolve_safe_path("$HOME/Documents") == home / "Documents"


def test_resolve_safe_path_anchors_relative_to_home_not_cwd():
    # 'Documents' (no leading slash) means $HOME/Documents, not CWD/Documents
    assert resolve_safe_path("Documents") == Path.home().resolve() / "Documents"


def test_resolve_safe_path_rejects_relative_that_escapes_home():
    # '..' that walks out of home is rejected after .resolve()
    assert resolve_safe_path("../etc") is None


# ------------------------------------------------------------- GrepTool: schema
def test_grep_describe_schema(fake_platform):
    td = GrepTool(fake_platform).describe()
    assert td.name == "grep"
    props = td.parameters["properties"]
    assert {"pattern", "path", "recursive"} <= set(props)
    assert td.parameters["required"] == ["pattern", "path"]


def test_grep_rejects_missing_args(fake_platform):
    res = GrepTool(fake_platform).run({})
    assert not res.ok
    assert "pattern" in res.message and "path" in res.message


def test_grep_rejects_path_outside_home(fake_platform):
    res = GrepTool(fake_platform).run({"pattern": "x", "path": "/etc/passwd"})
    assert not res.ok
    assert "no permitido" in res.message.lower() or "fuera" in res.message.lower()


# ------------------------------------------------------------- FindTool: schema + safety
def test_find_describe_schema(fake_platform):
    td = FindTool(fake_platform).describe()
    assert td.name == "find"
    props = td.parameters["properties"]
    assert {"name", "path", "type"} <= set(props)
    assert td.parameters["required"] == ["name", "path"]
    assert set(props["type"]["enum"]) == {"file", "dir", "both"}


def test_find_rejects_missing_args(fake_platform):
    res = FindTool(fake_platform).run({})
    assert not res.ok
    assert "name" in res.message and "path" in res.message


def test_find_rejects_path_outside_home(fake_platform):
    res = FindTool(fake_platform).run({"name": "*.py", "path": "/etc"})
    assert not res.ok
    assert "no permitido" in res.message.lower() or "fuera" in res.message.lower()


# -------------------------------------------------- ListProcessesTool: schema
def test_list_processes_describe_schema(fake_platform):
    td = ListProcessesTool(fake_platform).describe()
    assert td.name == "list_processes"
    assert "filter" in td.parameters["properties"]
    assert td.parameters["required"] == []        # filter is optional


# ----------------------------------------------------------- WhichTool: schema + safety
def test_which_describe_schema(fake_platform):
    td = WhichTool(fake_platform).describe()
    assert td.name == "which"
    assert "name" in td.parameters["properties"]
    assert td.parameters["required"] == ["name"]


def test_which_rejects_missing_name(fake_platform):
    res = WhichTool(fake_platform).run({})
    assert not res.ok


def test_which_rejects_flag_injection(fake_platform):
    res = WhichTool(fake_platform).run({"name": "-la"})
    assert not res.ok
    assert "inválidos" in res.message.lower() or "caracteres" in res.message.lower()


def test_which_rejects_path_separator(fake_platform):
    res = WhichTool(fake_platform).run({"name": "/usr/bin/ls"})
    assert not res.ok


# --------------------------------------- Tools.definitions: always-available merge
def test_definitions_include_all_always_available_system_tools(fake_platform):
    """Even when the intent only requests open_app, ALL system tools travel along."""
    defs = Tools(fake_platform).definitions((ToolsEnum.OPEN_APP,))
    names = {d.name for d in defs}
    assert "open_app" in names                                # explicitly requested
    assert {"grep", "find", "list_processes", "which"} <= names  # always-available


def test_definitions_no_duplicates_when_always_available_also_explicit(fake_platform):
    defs = Tools(fake_platform).definitions((ToolsEnum.OPEN_APP, ToolsEnum.GREP))
    names = [d.name for d in defs]
    assert names.count("grep") == 1
