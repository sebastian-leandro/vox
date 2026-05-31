"""Decision graph + nodes. Each node in isolation, then end-to-end with a fake
LLM (no Ollama, no network). The fake returns a pre-built sequence of
ChatResponses so we can drive the ReAct loop deterministically.
"""

import pytest

from backend.consts.command.ai import AGENT_MAX_ITERATIONS
from backend.consts.schemas import (
    ActionResult, ChatResponse, ChatToolCall, GraphNode,
    Intent, IntentEnum, ToolsEnum,
)
from backend.graph.context import GraphContext
from backend.graph.graph import IntentGraph
from backend.graph.nodes import (
    AgentLoopNode, ClassifyNode, DecisionNode, FactsNode, FallbackNode, RouterNode, ToolNode,
)
from backend.tools.tools import Tools
from tests.conftest import FakeClassifier


class _FakeAI:
    """LLMService stand-in: returns a queued list of ChatResponses, one per
    chat() call. Extra calls past the queue get an empty ChatResponse()."""

    def __init__(self, *responses: ChatResponse):
        self._responses = list(responses)
        self.calls = 0

    def chat(self, messages, tools, tool_choice="auto"):
        if self.calls < len(self._responses):
            r = self._responses[self.calls]
        else:
            r = ChatResponse()
        self.calls += 1
        return r


# --------------------------------------------------------------- nodes in isolation
@pytest.mark.skip(reason="deterministic router disabled — resolve() returns None for now")
def test_router_node_fills_intent():
    ctx = GraphContext(text="abrir firefox")
    assert RouterNode().run(ctx) == GraphNode.DECIDE
    assert ctx.intent is not None and ctx.intent.tool == ToolsEnum.OPEN_APP


def test_decision_executes_when_confident():
    intent = Intent(ToolsEnum.OPEN_APP, {"app": "firefox"}, confidence=0.95)
    assert DecisionNode().run(GraphContext(text="x", intent=intent)) == GraphNode.EXECUTE


def test_decision_hands_off_to_classify_when_unsure():
    assert DecisionNode().run(GraphContext(text="x", intent=None)) == GraphNode.CLASSIFY
    low = Intent(ToolsEnum.OPEN_APP, {}, confidence=0.1)
    assert DecisionNode().run(GraphContext(text="x", intent=low)) == GraphNode.CLASSIFY


def test_classify_picks_open_app_via_application_intent():
    """LLM classifier says APPLICATION_INTERVENTION → candidate_tools must
    include OPEN_APP. The actual LLM is stubbed (FakeClassifier)."""
    classifier = FakeClassifier(intents=[IntentEnum.APPLICATION_INTERVENTION])
    ctx = GraphContext(text="abrir el navegador del trabajo")
    assert ClassifyNode(classifier).run(ctx) == GraphNode.FACTS
    assert ToolsEnum.OPEN_APP in ctx.candidate_tools
    assert ctx.intents == [IntentEnum.APPLICATION_INTERVENTION]
    assert len(classifier.calls) == 1
    assert "abrir el navegador del trabajo" in classifier.calls[0]


def test_classify_empty_intents_offers_all_tools():
    """Classifier returns [] (model timed out, refused, etc.): fall back to the
    whole catalogue so the agent can still resolve."""
    ctx = GraphContext(text="xyz qwerty")
    ClassifyNode(FakeClassifier(intents=[])).run(ctx)
    assert ctx.candidate_tools == tuple(ToolsEnum)
    assert ctx.intents == []


def test_classify_multi_intent_unions_tools():
    """Classifier can return multiple intents — candidate_tools is the union
    (deduped, first-occurrence order)."""
    classifier = FakeClassifier(intents=[
        IntentEnum.APPLICATION_INTERVENTION,
        IntentEnum.SYSTEM_INTERVENTION,
    ])
    ctx = GraphContext(text="abrí firefox y bajame el volumen")
    ClassifyNode(classifier).run(ctx)
    assert ToolsEnum.OPEN_APP in ctx.candidate_tools
    assert ToolsEnum.SET_VOLUME in ctx.candidate_tools
    assert len(ctx.candidate_tools) == len(set(ctx.candidate_tools))  # no dups


def test_facts_node_injects_app_facts(fake_platform):
    ctx = GraphContext(text="x", candidate_tools=(ToolsEnum.OPEN_APP,))
    assert FactsNode(Tools(fake_platform)).run(ctx) == GraphNode.LLM
    assert "Apps que podés abrir" in ctx.facts


# ------------------------------------------------------------- AgentLoopNode
def test_agent_loop_executes_tool_then_responds_with_text(fake_platform):
    """Query path (find, NOT an EARLY_EXIT tool): tool_call → tool result →
    LLM responds text. Two iterations: the agent must summarise the raw
    result, so no early exit applies."""
    ai = _FakeAI(
        ChatResponse(tool_calls=(
            ChatToolCall(id="c1", tool=ToolsEnum.FIND, args={"name": "*.py", "path": "."}),
        )),
        ChatResponse(content="Listo, encontré varios archivos."),
    )
    ctx = GraphContext(text="buscame archivos python", candidate_tools=(ToolsEnum.FIND,))
    AgentLoopNode(ai, Tools(fake_platform)).run(ctx)
    assert ctx.result.ok
    assert "Listo" in ctx.result.message
    assert ai.calls == 2                              # full 2 iters (query path)


def test_agent_loop_simple_action_with_no_text_falls_back_to_tool_msg(fake_platform):
    """Action path: tool_call then no text → fall back to last ActionResult."""
    ai = _FakeAI(
        ChatResponse(tool_calls=(ChatToolCall(id="c1", tool=ToolsEnum.OPEN_APP, args={"app": "firefox"}),)),
        ChatResponse(),     # empty: no tool, no content
    )
    ctx = GraphContext(text="abrir firefox", candidate_tools=(ToolsEnum.OPEN_APP,))
    AgentLoopNode(ai, Tools(fake_platform)).run(ctx)
    assert ctx.result.ok
    assert "Firefox" in ctx.result.message       # comes from AppsTool's "Abriendo Firefox"


def test_agent_loop_text_only_no_tools(fake_platform):
    """Edge: LLM responds with text and no tool_call (rare but allowed)."""
    ai = _FakeAI(ChatResponse(content="qué tal"))
    ctx = GraphContext(text="hola", candidate_tools=tuple(ToolsEnum))
    AgentLoopNode(ai, Tools(fake_platform)).run(ctx)
    assert ctx.result.ok
    assert "qué tal" in ctx.result.message


def test_agent_loop_caps_at_max_iterations(fake_platform):
    """If the model keeps emitting tool_calls forever on a NON early-exit tool,
    the loop must cap rather than run unbounded. We use FIND with an invalid
    path so the tool returns ``ok=False`` immediately (no real filesystem walk)
    — the test exercises the iteration cap, not the find binary."""
    looping = ChatResponse(tool_calls=(
        ChatToolCall(id="c", tool=ToolsEnum.FIND,
                     args={"name": "ZZZ", "path": "/__nonexistent_for_test__"}),
    ))
    ai = _FakeAI(*([looping] * (AGENT_MAX_ITERATIONS + 5)))
    ctx = GraphContext(text="x", candidate_tools=(ToolsEnum.FIND,))
    AgentLoopNode(ai, Tools(fake_platform)).run(ctx)
    assert ai.calls == AGENT_MAX_ITERATIONS
    assert ctx.result.message                    # surfaced something, didn't crash


def test_agent_loop_early_exits_when_action_alone_succeeds(fake_platform):
    """Even WITHOUT a speak() in the same turn, a successful EARLY_EXIT
    action tool short-circuits the loop — speak is preferred but not
    required (HARD RULE 1 still asks for it, but adherence varies on small
    models, and waiting 10s for a redundant final text is worse UX than
    surfacing the tool's own message immediately)."""
    ai = _FakeAI(
        ChatResponse(tool_calls=(
            ChatToolCall(id="c1", tool=ToolsEnum.OPEN_APP, args={"app": "firefox"}),
        )),
        ChatResponse(content="THIS SHOULD NOT BE REACHED"),
    )
    class _NoopSpeech:
        def say(self, text): pass
    ctx = GraphContext(text="open firefox", candidate_tools=(ToolsEnum.OPEN_APP,))
    AgentLoopNode(ai, Tools(fake_platform, speech=_NoopSpeech())).run(ctx)
    assert ctx.result.ok
    assert "Firefox" in ctx.result.message
    assert ai.calls == 1                              # ONE LLM call only


def test_agent_loop_early_exits_on_speak_plus_action(fake_platform):
    """When iter 1 has speak() + a successful EARLY_EXIT action tool, we
    short-circuit the same way — speak is encouraged but not the gate.
    The user-facing result is the action tool's own message.
    """
    ai = _FakeAI(
        ChatResponse(tool_calls=(
            ChatToolCall(id="c1", tool=ToolsEnum.OPEN_APP, args={"app": "firefox"}),
            ChatToolCall(id="c2", tool=ToolsEnum.SPEAK,    args={"text": "Opening Firefox."}),
        )),
        # If anything sneaks past the early exit, the second response would
        # be served — this empty ChatResponse would then break the assertion
        # below because `result.message` wouldn't contain "Firefox".
        ChatResponse(content="THIS SHOULD NOT BE REACHED"),
    )
    # Speech queue mock so SpeakTool can be registered (Tools(speech=...))
    class _NoopSpeech:
        def say(self, text): pass
    ctx = GraphContext(text="open firefox",
                       candidate_tools=(ToolsEnum.OPEN_APP, ToolsEnum.SPEAK))
    AgentLoopNode(ai, Tools(fake_platform, speech=_NoopSpeech())).run(ctx)
    assert ctx.result.ok
    # Result message is the AppsTool's "Abriendo Firefox", NOT the agent text.
    assert "Firefox" in ctx.result.message
    assert "SHOULD NOT" not in ctx.result.message
    # Critical: only ONE LLM call (the one with the tool_calls) — no second iter.
    assert ai.calls == 1


def test_agent_loop_no_early_exit_for_queries(fake_platform):
    """Query tools (find/grep/...) ARE NOT in EARLY_EXIT_TOOLS — the agent
    MUST get a second iteration to interpret their raw output for the user."""
    ai = _FakeAI(
        ChatResponse(tool_calls=(
            ChatToolCall(id="c1", tool=ToolsEnum.FIND,  args={"name": "*.py", "path": "."}),
            ChatToolCall(id="c2", tool=ToolsEnum.SPEAK, args={"text": "Searching."}),
        )),
        ChatResponse(content="Found 12 files."),
    )
    class _NoopSpeech:
        def say(self, text): pass
    ctx = GraphContext(text="find python", candidate_tools=(ToolsEnum.FIND, ToolsEnum.SPEAK))
    AgentLoopNode(ai, Tools(fake_platform, speech=_NoopSpeech())).run(ctx)
    assert ctx.result.ok
    assert "Found 12 files" in ctx.result.message
    # Two LLM calls confirms we did NOT early-exit.
    assert ai.calls == 2


def test_agent_loop_no_early_exit_on_action_failure(fake_platform):
    """If the action tool failed (`ok=False`), DO NOT early-exit — the agent
    needs a second iteration to narrate the error to the user."""
    # AppsTool returns ok=False for unknown apps.
    ai = _FakeAI(
        ChatResponse(tool_calls=(
            ChatToolCall(id="c1", tool=ToolsEnum.OPEN_APP, args={"app": "doesnotexist"}),
            ChatToolCall(id="c2", tool=ToolsEnum.SPEAK,    args={"text": "Opening."}),
        )),
        ChatResponse(content="That app is not in the allow-list."),
    )
    class _NoopSpeech:
        def say(self, text): pass
    ctx = GraphContext(text="open xyz",
                       candidate_tools=(ToolsEnum.OPEN_APP, ToolsEnum.SPEAK))
    AgentLoopNode(ai, Tools(fake_platform, speech=_NoopSpeech())).run(ctx)
    assert "not in the allow-list" in ctx.result.message
    assert ai.calls == 2                              # full 2 iters


def test_agent_loop_runs_multiple_tool_calls_in_parallel(fake_platform):
    """When the LLM emits several tool_calls in one iteration, all of them
    execute in parallel. Both apps are launched. The early-exit then kicks
    in (both are EARLY_EXIT_TOOLS), so we surface the first one's message
    directly — no second LLM call needed for this happy path."""
    ai = _FakeAI(
        ChatResponse(tool_calls=(
            ChatToolCall(id="c1", tool=ToolsEnum.OPEN_APP, args={"app": "firefox"}),
            ChatToolCall(id="c2", tool=ToolsEnum.OPEN_APP, args={"app": "vivaldi"}),
        )),
        ChatResponse(content="THIS SHOULD NOT BE REACHED"),
    )
    ctx = GraphContext(text="abrí firefox y vivaldi", candidate_tools=(ToolsEnum.OPEN_APP,))
    AgentLoopNode(ai, Tools(fake_platform)).run(ctx)
    assert ctx.result.ok
    # Both apps were spawned in parallel — that's the assertion that matters.
    assert len(fake_platform.spawned) == 2
    spawned_argvs = [s[0] for s in fake_platform.spawned]
    assert ["firefox"] in spawned_argvs
    assert ["vivaldi"] in spawned_argvs
    # Early-exit fired: only one LLM call, no "I opened both" follow-up.
    assert ai.calls == 1


def test_agent_loop_survives_backend_error(fake_platform):
    """An exception inside ai.chat() surfaces as a failed ActionResult."""
    class _BoomAI:
        def chat(self, *a, **k):
            raise RuntimeError("ollama down")
    ctx = GraphContext(text="x", candidate_tools=tuple(ToolsEnum))
    AgentLoopNode(_BoomAI(), Tools(fake_platform)).run(ctx)
    assert not ctx.result.ok
    assert "ollama down" in ctx.result.message


# ------------------------------------------------------------------------ end to end
@pytest.mark.skip(reason="deterministic router disabled — 'abrir firefox' now goes via LLM, not router")
def test_graph_deterministic_path(fake_platform):
    result = IntentGraph(Tools(fake_platform), _FakeAI(), FakeClassifier()).run("abrir firefox")
    assert result.ok
    assert fake_platform.spawned[0][0] == ["firefox"]


def test_graph_llm_path_resolves_via_agent_loop(fake_platform):
    """Router returns None → CLASSIFY → FACTS → AgentLoop → tool runs, text returned."""
    ai = _FakeAI(
        ChatResponse(tool_calls=(ChatToolCall(id="c1", tool=ToolsEnum.OPEN_APP, args={"app": "vivaldi"}),)),
        ChatResponse(content="Abrí Vivaldi."),
    )
    classifier = FakeClassifier(intents=[IntentEnum.APPLICATION_INTERVENTION])
    result = IntentGraph(Tools(fake_platform), ai, classifier).run("abrí el navegador del trabajo")
    assert result.ok
    assert fake_platform.spawned[0][0][0] == "vivaldi"
    assert "Vivaldi" in result.message


def test_graph_unresolved_returns_no_answer_when_llm_is_silent(fake_platform):
    """LLM emits nothing → ctx.result is the '(sin respuesta)' fallback, no tools ran."""
    result = IntentGraph(Tools(fake_platform), _FakeAI(), FakeClassifier()).run("qué hora es")
    assert not result.ok
    assert fake_platform.spawned == []
