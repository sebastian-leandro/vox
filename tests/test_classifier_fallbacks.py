"""Fallback parsing paths in :func:`_extract_tool_args`.

Small models (qwen3:0.6b) sometimes ignore ``tool_choice`` and leak the JSON
into ``content``. The classifier must recover instead of returning None."""

from __future__ import annotations

from types import SimpleNamespace

from backend.ai.classifier import _extract_tool_args


def _resp(content: str = "", tool_calls=None):
    """Build a fake OpenAI-shaped response with optional content + tool_calls."""
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def _tc(name: str, args: str):
    return SimpleNamespace(id="x", function=SimpleNamespace(name=name, arguments=args))


# ----------------------------------------------------------------- happy path
def test_extracts_from_tool_call_when_present():
    r = _resp(tool_calls=[_tc("classify_intents", '{"intents": ["system_intervention"]}')])
    assert _extract_tool_args(r) == {"intents": ["system_intervention"]}


# ----------------------------------------------------------------- fallback to content
def test_fallback_parses_plain_json_in_content():
    """qwen3:0.6b leaks the JSON into content with no fence."""
    r = _resp(content='{"intents": ["application_intervention"]}')
    assert _extract_tool_args(r) == {"intents": ["application_intervention"]}


def test_fallback_strips_json_code_fence():
    r = _resp(content='```json\n{"intents": ["system_intervention"]}\n```')
    assert _extract_tool_args(r) == {"intents": ["system_intervention"]}


def test_fallback_strips_unlabelled_code_fence():
    r = _resp(content='```\n{"intents": ["system_intervention"]}\n```')
    assert _extract_tool_args(r) == {"intents": ["system_intervention"]}


def test_fallback_rejects_non_object_content():
    """A bare array in content is not a valid args dict — drop it."""
    r = _resp(content='["system_intervention"]')
    assert _extract_tool_args(r) is None


def test_fallback_returns_none_on_garbage_content():
    r = _resp(content="I don't know how to answer")
    assert _extract_tool_args(r) is None


def test_tool_call_path_wins_over_content():
    """If the model honoured tool_choice, we use that result even if content
    also has JSON — tool_calls is the authoritative channel."""
    r = _resp(
        content='{"intents": ["unknown"]}',
        tool_calls=[_tc("classify_intents", '{"intents": ["system_intervention"]}')],
    )
    assert _extract_tool_args(r) == {"intents": ["system_intervention"]}


def test_tool_call_with_broken_json_falls_through_to_content():
    """If the tool_call args are unparseable, we still try content."""
    r = _resp(
        content='{"intents": ["system_intervention"]}',
        tool_calls=[_tc("classify_intents", "{broken")],
    )
    assert _extract_tool_args(r) == {"intents": ["system_intervention"]}


def test_returns_none_on_empty_response():
    assert _extract_tool_args(_resp()) is None
