"""IntentClassifier + ClassifyPrompt — split tests after the refactor.

Two layers tested separately:
- :class:`ClassifyPrompt` (``app/prompts/classify.py``) builds messages + the
  fake-tool schema. No LLM call — pure data assembly.
- :class:`IntentClassifier` (``app/ai/classifier.py``) is the transport: takes
  pre-built messages and returns the parsed tool args. We fake the OpenAI
  client with a tiny stub returning the same shape as the real SDK.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from backend.ai.classifier import IntentClassifier, _extract_tool_args
from backend.consts.command.intents import INTENT_DESCRIPTIONS
from backend.consts.schemas import IntentEnum
from backend.prompts.classify import FAKE_TOOL_NAME, ClassifyPrompt


# ---------------------------------------------------------------- ClassifyPrompt
def test_prompt_messages_have_system_and_user_roles():
    p = ClassifyPrompt(prompt="open firefox", intent_descriptions=INTENT_DESCRIPTIONS)
    msgs = p.messages()
    assert [m["role"] for m in msgs] == ["system", "user"]
    assert "open firefox" in msgs[1]["content"]


def test_prompt_system_lists_all_intents():
    p = ClassifyPrompt(prompt="x", intent_descriptions=INTENT_DESCRIPTIONS)
    sys_msg = p.system_message()
    for intent in IntentEnum:
        assert intent.value in sys_msg


def test_prompt_system_includes_hard_rules():
    """The model must always invoke the fake tool — the rule belongs at the end."""
    p = ClassifyPrompt(prompt="x", intent_descriptions=INTENT_DESCRIPTIONS)
    sys_msg = p.system_message()
    assert "HARD RULES" in sys_msg
    # The HARD RULES header must be the last section header
    headers = [line for line in sys_msg.split("\n")
               if line.startswith("=== ") and line.endswith(" ===")]
    assert "HARD RULES" in headers[-1]


def test_prompt_memory_block_only_when_provided():
    """Until conversation memory is wired, the block is omitted entirely."""
    empty = ClassifyPrompt(prompt="x", intent_descriptions=INTENT_DESCRIPTIONS)
    assert "Recent context" not in empty.system_message()
    with_mem = ClassifyPrompt(prompt="x", intent_descriptions=INTENT_DESCRIPTIONS,
                              memory="Last turn: user opened firefox.")
    assert "Recent context" in with_mem.system_message()
    assert "opened firefox" in with_mem.system_message()


def test_prompt_tool_schema_matches_intent_enum():
    """The fake-tool's enum MUST mirror IntentEnum exactly — drift would let
    the model emit labels the parser then drops silently."""
    p = ClassifyPrompt(prompt="x", intent_descriptions=INTENT_DESCRIPTIONS)
    tools = p.tool_schema()
    assert len(tools) == 1
    fn = tools[0]["function"]
    assert fn["name"] == FAKE_TOOL_NAME
    enum = fn["parameters"]["properties"]["intents"]["items"]["enum"]
    assert set(enum) == {i.value for i in IntentEnum}


def test_prompt_tool_choice_forces_fake_tool():
    p = ClassifyPrompt(prompt="x", intent_descriptions=INTENT_DESCRIPTIONS)
    tc = p.tool_choice()
    assert tc["type"] == "function"
    assert tc["function"]["name"] == FAKE_TOOL_NAME


# ---------------------------------------------------------------- fake client
def _response_with_tool_call(name: str, arguments_json: str):
    tool_call = SimpleNamespace(
        id="call_x",
        function=SimpleNamespace(name=name, arguments=arguments_json),
    )
    message = SimpleNamespace(content="", tool_calls=[tool_call])
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def _response_no_tool_calls():
    message = SimpleNamespace(content="(no tool)", tool_calls=None)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class FakeClient:
    def __init__(self, response: Any | Exception):
        self._response = response
        self.last_kwargs: dict | None = None
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create),
        )

    def _create(self, **kwargs):
        self.last_kwargs = kwargs
        if isinstance(self._response, Exception):
            raise self._response
        return self._response


_MESSAGES = [{"role": "system", "content": "..."}, {"role": "user", "content": "x"}]
_TOOLS = [{"type": "function", "function": {"name": "classify_intents",
                                             "parameters": {"type": "object"}}}]
_TOOL_CHOICE = {"type": "function", "function": {"name": "classify_intents"}}


# ---------------------------------------------------------------- IntentClassifier.call
def test_call_returns_parsed_args():
    client = FakeClient(_response_with_tool_call("classify_intents",
                                                  '{"intents": ["system_intervention"]}'))
    out = IntentClassifier(client, "m").call(_MESSAGES, _TOOLS, _TOOL_CHOICE)
    assert out == {"intents": ["system_intervention"]}


def test_call_returns_none_on_missing_tool_call():
    client = FakeClient(_response_no_tool_calls())
    assert IntentClassifier(client, "m").call(_MESSAGES, _TOOLS, _TOOL_CHOICE) is None


def test_call_returns_none_on_broken_json():
    client = FakeClient(_response_with_tool_call("classify_intents", "{not json"))
    assert IntentClassifier(client, "m").call(_MESSAGES, _TOOLS, _TOOL_CHOICE) is None


def test_call_returns_none_on_client_exception():
    client = FakeClient(RuntimeError("ollama down"))
    assert IntentClassifier(client, "m").call(_MESSAGES, _TOOLS, _TOOL_CHOICE) is None


def test_call_returns_none_on_empty_messages():
    client = FakeClient(_response_with_tool_call("classify_intents", '{"intents": []}'))
    assert IntentClassifier(client, "m").call([], _TOOLS, _TOOL_CHOICE) is None
    assert client.last_kwargs is None              # confirms no network call attempted


def test_call_passes_keep_alive_to_ollama():
    """keep_alive travels in extra_body so Ollama releases the model from VRAM
    after the configured idle window. OpenAI ignores unknown fields."""
    client = FakeClient(_response_with_tool_call("classify_intents", '{"intents": []}'))
    IntentClassifier(client, "qwen3:0.6b", keep_alive="30s").call(_MESSAGES, _TOOLS, _TOOL_CHOICE)
    assert client.last_kwargs["extra_body"] == {"keep_alive": "30s"}


def test_call_no_keep_alive_when_unset():
    client = FakeClient(_response_with_tool_call("classify_intents", '{"intents": []}'))
    IntentClassifier(client, "gpt-4o-mini").call(_MESSAGES, _TOOLS, _TOOL_CHOICE)
    assert "extra_body" not in client.last_kwargs


def test_call_forwards_messages_tools_and_tool_choice():
    client = FakeClient(_response_with_tool_call("classify_intents", '{"intents": []}'))
    IntentClassifier(client, "m").call(_MESSAGES, _TOOLS, _TOOL_CHOICE)
    kw = client.last_kwargs
    assert kw["messages"] is _MESSAGES
    assert kw["tools"] is _TOOLS
    assert kw["tool_choice"] is _TOOL_CHOICE


# ---------------------------------------------------------------- _extract_tool_args (unit)
def test_extract_tool_args_returns_dict():
    r = _response_with_tool_call("classify_intents", '{"intents": ["x"]}')
    assert _extract_tool_args(r) == {"intents": ["x"]}


def test_extract_tool_args_handles_missing_tool_calls():
    assert _extract_tool_args(_response_no_tool_calls()) is None
