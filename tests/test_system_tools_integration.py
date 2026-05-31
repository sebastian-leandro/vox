"""Live integration tests for the system tools.

These actually run grep / find / ps / which against the OS. They use a temp
directory under $HOME so the path-allowlist accepts them and we don't pollute
the real home. Each test reports the latency (visible with `pytest -s`) so
we have a baseline of how each tool performs on typical inputs.
"""

from __future__ import annotations

import tempfile
import time
from pathlib import Path

import pytest

from backend.tools.system.find import FindTool
from backend.tools.system.grep import GrepTool
from backend.tools.system.list_processes import ListProcessesTool
from backend.tools.system.which import WhichTool


@pytest.fixture
def tmp_under_home():
    """Temporary directory under $HOME, so resolve_safe_path accepts it."""
    with tempfile.TemporaryDirectory(dir=Path.home(), prefix="vox_test_") as d:
        yield Path(d)


def _measure(label: str, fn):
    """Run ``fn()`` and print a one-line latency report (visible with -s)."""
    t0 = time.perf_counter()
    result = fn()
    elapsed_ms = (time.perf_counter() - t0) * 1000
    print(f"\n    [{label}] {elapsed_ms:7.1f} ms  ok={result.ok}")
    return result


# ------------------------------------------------------------------------- grep
def test_grep_finds_pattern_in_real_file(tmp_under_home, fake_platform):
    (tmp_under_home / "hello.py").write_text(
        "def hello():\n    return 'world'\n"
    )
    result = _measure(
        "grep 'hello' under tmpdir",
        lambda: GrepTool(fake_platform).run({
            "pattern": "hello",
            "path": str(tmp_under_home),
        }),
    )
    assert result.ok
    assert "hello" in result.message


def test_grep_reports_no_match_cleanly(tmp_under_home, fake_platform):
    (tmp_under_home / "empty.txt").write_text("nada que ver\n")
    result = _measure(
        "grep miss",
        lambda: GrepTool(fake_platform).run({
            "pattern": "patron_que_no_existe_xyz",
            "path": str(tmp_under_home),
        }),
    )
    assert result.ok
    assert "sin coincidencias" in result.message


# ------------------------------------------------------------------------- find
def test_find_python_files(tmp_under_home, fake_platform):
    (tmp_under_home / "a.py").write_text("")
    (tmp_under_home / "b.txt").write_text("")
    sub = tmp_under_home / "sub"
    sub.mkdir()
    (sub / "c.py").write_text("")

    result = _measure(
        "find '*.py' under tmpdir",
        lambda: FindTool(fake_platform).run({
            "name": "*.py",
            "path": str(tmp_under_home),
        }),
    )
    assert result.ok
    assert "a.py" in result.message
    assert "c.py" in result.message      # recursive by default
    assert "b.txt" not in result.message


def test_find_partial_success_when_some_subdir_is_unreadable(tmp_under_home, fake_platform):
    """find returns matches from readable paths even when a subdir is not
    readable (permission denied). This is what hits in real $HOME: waydroid,
    docker volumes, etc. emit Permission denied but the rest is fine."""
    import os

    (tmp_under_home / "ok.py").write_text("")
    locked = tmp_under_home / "locked"
    locked.mkdir()
    (locked / "hidden.py").write_text("")
    os.chmod(locked, 0o000)
    try:
        result = _measure(
            "find with unreadable subdir",
            lambda: FindTool(fake_platform).run({
                "name": "*.py",
                "path": str(tmp_under_home),
            }),
        )
        # Partial success — the readable .py shows up despite stderr noise
        assert result.ok
        assert "ok.py" in result.message
    finally:
        os.chmod(locked, 0o755)        # restore so pytest can clean up


def test_find_type_dir_only(tmp_under_home, fake_platform):
    (tmp_under_home / "file.txt").write_text("")
    (tmp_under_home / "sub").mkdir()

    result = _measure(
        "find type=dir",
        lambda: FindTool(fake_platform).run({
            "name": "*",
            "path": str(tmp_under_home),
            "type": "dir",
        }),
    )
    assert result.ok
    assert "sub" in result.message
    assert "file.txt" not in result.message


# ---------------------------------------------------------------- list_processes
def test_list_processes_returns_some_processes(fake_platform):
    result = _measure(
        "ps all",
        lambda: ListProcessesTool(fake_platform).run({}),
    )
    assert result.ok
    # The pytest process itself should be in there.
    assert "PID" in result.message.upper() or "python" in result.message.lower()


def test_list_processes_filters_by_substring(fake_platform):
    result = _measure(
        "ps filter=python",
        lambda: ListProcessesTool(fake_platform).run({"filter": "python"}),
    )
    assert result.ok
    # We're running under python right now; at least one entry must match.
    assert "python" in result.message.lower()


# ------------------------------------------------------------------------ which
def test_which_finds_python(fake_platform):
    result = _measure(
        "which python3",
        lambda: WhichTool(fake_platform).run({"name": "python3"}),
    )
    assert result.ok
    assert "/" in result.message    # absolute path returned


def test_which_handles_nonexistent_binary(fake_platform):
    result = _measure(
        "which nope-bin",
        lambda: WhichTool(fake_platform).run({"name": "nope-bin-xyz"}),
    )
    assert not result.ok
    assert "no encontrado" in result.message.lower()
