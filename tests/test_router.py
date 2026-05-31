"""Router (layer 1): transcribed text -> Intent(tool, args). Pure, deterministic.

NOTE: the deterministic router is currently disabled (every command flows to
the LLM). These tests are preserved as regression for when we re-enable a
robust matcher; for now they're skipped at module level."""

import pytest

from backend.consts.schemas import ToolsEnum
from backend.router.router import resolve

pytestmark = pytest.mark.skip(reason="deterministic router disabled — everything goes to the LLM for now")


@pytest.mark.parametrize("text, app", [
    ("abrir firefox", "firefox"),
    ("abre firefox", "firefox"),
    ("ABRIR FIREFOX", "firefox"),          # case-insensitive
    ("abrir vivaldi", "vivaldi"),
    ("abrir google chrome", "chrome"),
    ("abrir código", "code"),              # accent normalised -> "codigo"
    ("lanzá spotify", "spotify"),
    ("firefox", "firefox"),                # bare app name, no verb
])
def test_resolve_known_apps(text, app):
    intent = resolve(text)
    assert intent is not None
    assert intent.tool == ToolsEnum.OPEN_APP
    assert intent.args["app"] == app


@pytest.mark.parametrize("text", [
    "", "   ", "qué hora es", "hola cómo estás", "reproduce música",
])
def test_resolve_unknown_returns_none(text):
    assert resolve(text) is None


def test_verb_raises_confidence():
    assert resolve("abrir firefox").confidence > resolve("firefox").confidence


def test_profile_extraction():
    intent = resolve("abrir vivaldi con perfil data4sales")
    assert intent.args["app"] == "vivaldi"
    assert intent.args["profile"] == "data4sales"


def test_profile_marker_variants():
    assert resolve("abrir firefox perfil santiago").args["profile"] == "santiago"
    assert resolve("abrir firefox with profile work").args["profile"] == "work"


def test_longest_alias_wins():
    assert resolve("abrir google chrome").args["app"] == "chrome"


def test_profile_marker_tolerates_typo():
    # Whisper mis-hears "perfil" as "perpil"; the fuzzy marker still extracts it.
    intent = resolve("open vivaldi perpil datas for sales")
    assert intent.args["app"] == "vivaldi"
    assert "datas for sales" in intent.args["profile"]


def test_strips_punctuation():
    intent = resolve("¡¡¡Abrir Firefox!!!")
    assert intent is not None
    assert intent.args["app"] == "firefox"


# ---- search-verb gate: don't deterministically execute on query commands ----
@pytest.mark.parametrize("text", [
    "buscame archivos python en mi home",       # the original bug
    "encontrame archivos en home",
    "mostrame los procesos",
    "listame los archivos en home",
    "qué tenemos en la carpeta home",
    "qué tengo en home",
])
def test_search_verbs_defer_to_llm(text):
    """Sentences with search/query verbs return None so the LLM can pick the
    right tool (grep/find/list_processes), even when an app alias appears as
    a substring (e.g. 'archivos' → file manager)."""
    assert resolve(text) is None


def test_search_verb_fuzzy_tolerates_whisper_typo():
    # Whisper sometimes drops the 's': "buscame" -> "bucame". Still defer.
    assert resolve("bucame archivos python en mi home") is None


def test_open_command_still_works_with_search_gate_in_place():
    # Sanity: legitimate open commands still resolve deterministically.
    intent = resolve("abrir firefox")
    assert intent is not None
    assert intent.tool == ToolsEnum.OPEN_APP and intent.args["app"] == "firefox"
