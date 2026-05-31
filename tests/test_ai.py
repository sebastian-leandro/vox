"""AI backends: the chat() round-trip via the OpenAI protocol (mocked client) +
the local-first factory rules. No Ollama, no API key, no network.
"""

from types import SimpleNamespace

import pytest

from backend.ai._client import chat_via_openai, to_openai_tools
from backend.ai.factory import get_ai_service, get_classifier
from backend.consts.command.ai import (
    DEFAULT_CLASSIFIER_MODEL, DEFAULT_LOCAL_MODEL, OPENAI_API_KEY_ENV,
)
from backend.consts.schemas import AIBackend, ToolDefinition, ToolsEnum

TOOLS = [ToolDefinition(name="open_app", description="x",
                        parameters={"type": "object", "properties": {}})]


def _client_returning(*, tool_name: str | None = None, arguments: str = "{}",
                     content: str = "", tool_id: str = "c0"):
    """Minimal OpenAI-client stand-in. Builds one assistant message with
    optional text content and at most one tool_call."""
    calls = None
    if tool_name is not None:
        calls = [SimpleNamespace(
            id=tool_id,
            function=SimpleNamespace(name=tool_name, arguments=arguments),
        )]
    message = SimpleNamespace(content=content, tool_calls=calls)
    response = SimpleNamespace(choices=[SimpleNamespace(message=message)])
    return SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: response))
    )


_MSGS = [{"role": "user", "content": "x"}]


def test_chat_parses_tool_call_into_chat_response():
    client = _client_returning(
        tool_name="open_app",
        arguments='{"app": "firefox", "profile": "work"}',
    )
    resp = chat_via_openai(client, "m", _MSGS, TOOLS)
    assert len(resp.tool_calls) == 1
    tc = resp.tool_calls[0]
    assert tc.id == "c0"
    assert tc.tool == ToolsEnum.OPEN_APP
    assert tc.args == {"app": "firefox", "profile": "work"}


def test_chat_returns_text_content_when_no_tool_call():
    client = _client_returning(content="hola, qué tal")
    resp = chat_via_openai(client, "m", _MSGS, TOOLS)
    assert resp.tool_calls == ()
    assert "hola" in resp.content


def test_chat_drops_unknown_tool_names():
    """A hallucinated tool name not in ToolsEnum is silently dropped — never
    returned as a runnable call."""
    client = _client_returning(tool_name="delete_everything")
    resp = chat_via_openai(client, "m", _MSGS, TOOLS)
    assert resp.tool_calls == ()


def test_to_openai_tools_format():
    out = to_openai_tools(TOOLS)
    assert out[0]["type"] == "function"
    assert out[0]["function"]["name"] == "open_app"


# -------------------------------------------------------------- factory rules
def test_factory_defaults_to_local():
    from backend.ai.llm import LocalLLM
    assert isinstance(get_ai_service(AIBackend.LOCAL), LocalLLM)


def test_factory_openai_requires_key(monkeypatch):
    monkeypatch.delenv(OPENAI_API_KEY_ENV, raising=False)
    with pytest.raises(RuntimeError):
        get_ai_service(AIBackend.OPENAI)


def test_factory_openai_with_key(monkeypatch):
    monkeypatch.setenv(OPENAI_API_KEY_ENV, "sk-test")
    from backend.ai.llm import OpenAILLM
    assert isinstance(get_ai_service(AIBackend.OPENAI), OpenAILLM)


# ----- settings model wiring (regression: the persisted model was ignored) ---
def test_factory_local_uses_settings_model():
    """The persisted agent model must reach the local backend. Regression for
    the settings→factory disconnect (the UI model picker used to be a no-op)."""
    svc = get_ai_service(AIBackend.LOCAL, "qwen3:8b")
    assert svc._model == "qwen3:8b"


def test_factory_local_defaults_model_when_none():
    assert get_ai_service(AIBackend.LOCAL)._model == DEFAULT_LOCAL_MODEL


def test_classifier_local_uses_settings_model():
    clf = get_classifier(AIBackend.LOCAL, "qwen3:1.7b")
    assert clf._model == "qwen3:1.7b"


def test_classifier_local_defaults_model_when_none():
    assert get_classifier(AIBackend.LOCAL)._model == DEFAULT_CLASSIFIER_MODEL


# ----------------------------------------------------------- AgentPrompt smoke
class _FakePlatform:
    os_name = "linux"

    def system_info(self) -> str:
        return "Sistema operativo: TestOS\nArquitectura: x86_64"


def test_agent_prompt_system_is_guidance_not_tool_list():
    from backend.prompts.agent import AgentPrompt

    seg = AgentPrompt(prompt="abrir firefox", tools=TOOLS, platform=_FakePlatform(),
                      facts="Apps: firefox, chrome").create_prompt()
    # Tools are NOT listed/described in the system — only generic guidance.
    # Their schema travels in the native tools= parameter (see test_to_openai_tools_format).
    assert "open_app" not in seg["system"]
    assert "tools" in seg["system"].lower()          # tools-channel guidance block present
    assert "Apps: firefox, chrome" in seg["system"]  # runtime info block
    assert "TestOS" in seg["system"]                 # OS info via platform.system_info()
    assert "abrir firefox" in seg["content"]         # user command
    assert "tools" not in seg                        # no tools-as-text segment (dict key, not substring)


def test_agent_prompt_omits_facts_block_when_empty():
    from backend.prompts.agent import AgentPrompt

    seg = AgentPrompt(prompt="x", tools=TOOLS, platform=_FakePlatform()).create_prompt()
    assert "Available data" not in seg["system"]     # no empty facts section


def test_agent_prompt_hard_rules_at_end():
    """Recency bias matters — hard rules must be the LAST block before generation,
    so the model sees them in its most recent tokens before generating."""
    from backend.prompts.agent import AgentPrompt

    sys = AgentPrompt(prompt="x", tools=TOOLS, platform=_FakePlatform(),
                      voice_language="en").system_message()
    headers = [line for line in sys.split("\n")
               if line.startswith("=== ") and line.endswith(" ===")]
    assert headers, "no section headers in system prompt"
    assert "HARD RULES" in headers[-1], (
        f"hard rules must be the last block; got order: {[h for h in headers]}"
    )


def test_agent_prompt_hard_rules_mention_speak_obligation():
    """The hard rules must impose the 'always speak with action tools' obligation —
    it's the rule that makes the assistant feel responsive."""
    from backend.prompts.agent import AgentPrompt

    sys = AgentPrompt(prompt="x", tools=TOOLS, platform=_FakePlatform(),
                      voice_language="en").system_message()
    rules_idx = sys.index("HARD RULES")
    tail = sys[rules_idx:].lower()
    assert "speak" in tail and "must" in tail
    # The audio-language rule must also be there (downstream of voice_language).
    assert "**en**" in tail or " en " in tail
