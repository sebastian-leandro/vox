"""ClassifyNode — orchestrates the classification step.

Three responsibilities split cleanly between layers:
- Prompt (``app/prompts/classify.py``) — assembles the messages + fake-tool schema.
- Transport (``app/ai/classifier.py``) — makes the forced-tool-call.
- This node — composes the prompt, hands it to the transport, parses the
  returned args into IntentEnum values, maps them to tools via INTENT_TOOLS,
  and writes them to the graph context.

Template-method shape: ``run`` (graph contract) → ``classify`` (async
orchestration; ``asyncio.gather`` already set up so future parallel sub-tasks
like memory fetch are one comma away) → ``get_intentions`` (the actual call)."""

from __future__ import annotations

import asyncio
from typing import List

from backend.ai.classifier import IntentClassifier
from backend.consts.command.intents import INTENT_DESCRIPTIONS, INTENT_TOOLS
from backend.consts.schemas import GraphNode, IntentEnum, ToolsEnum
from backend.graph.base import Node
from backend.graph.context import GraphContext
from backend.prompts.classify import ClassifyPrompt


class ClassifyNode(Node):
    def __init__(self, classifier: IntentClassifier):
        self._classifier = classifier

    # ------------------------------------------------------------------
    # Async pipeline (template method body)
    # ------------------------------------------------------------------
    async def get_intentions(self, ctx: GraphContext) -> List[IntentEnum]:
        """Build the ClassifyPrompt, call the classifier, parse the returned
        args into IntentEnum values. Runs the sync call in a worker thread so
        any other async sub-task added later can run in parallel."""
        prompt = ClassifyPrompt(prompt=ctx.text, intent_descriptions=INTENT_DESCRIPTIONS, memory=ctx.memory)
        args = await asyncio.to_thread(
            self._classifier.call,
            prompt.messages(),
            prompt.tool_schema(),
            prompt.tool_choice(),
        )
        return _parse_intents(args)

    async def classify(self, ctx: GraphContext) -> None:
        """Orchestrate. Today: one task. Tomorrow: ``asyncio.gather(get_intentions,
        fetch_memory, ...)`` — adding a task is one comma, no structural change.

        Empty classifier output (model timed out / refused / returned UNKNOWN)
        falls back to the whole catalogue so the agent loop still has a chance
        to resolve the command."""
        intents, = await asyncio.gather(
            self.get_intentions(ctx),
            # future parallel tasks land here (memory fetch, embeddings, ...)
        )
        ctx.intents = intents
        tools = _tools_for_intents(intents)
        ctx.candidate_tools = tools or tuple(ToolsEnum)

    # ------------------------------------------------------------------
    # Graph contract
    # ------------------------------------------------------------------
    def run(self, ctx: GraphContext) -> GraphNode | None:
        asyncio.run(self.classify(ctx))
        return GraphNode.FACTS


# --- helpers ----------------------------------------------------------------
def _parse_intents(args: dict | None) -> list[IntentEnum]:
    """Map ``args["intents"]`` (list of strings) to ordered, deduplicated
    IntentEnum values. Unknown labels are dropped silently."""
    if not args:
        return []
    raw = args.get("intents") or []
    seen: list[IntentEnum] = []
    for value in raw:
        try:
            intent = IntentEnum(str(value).strip().lower())
        except ValueError:
            continue
        if intent not in seen:
            seen.append(intent)
    return seen


def _tools_for_intents(intents: List[IntentEnum]) -> tuple[ToolsEnum, ...]:
    """Union of tools granted by each intent, preserving first-occurrence
    order. Empty intents → empty tuple; the caller (graph) then falls back
    to the whole catalogue."""
    if not intents:
        return ()
    seen: list[ToolsEnum] = []
    for intent in intents:
        for t in INTENT_TOOLS.get(intent, ()):
            if t not in seen:
                seen.append(t)
    return tuple(seen)
