"""IntentGraph — wires the nodes and walks them to handle one command.

Flow: ROUTER → DECIDE → (confident) EXECUTE
                       → (else)     CLASSIFY → FACTS → LLM → (resolved) EXECUTE
                                                              → (else)     FALLBACK

Adding a node = register it here and redirect an edge (the GraphNode a node returns).
Two LLMs are wired: a small classifier (CLASSIFY) and the big agent (LLM).
"""

from __future__ import annotations

from backend.ai.base import LLMService
from backend.ai.classifier import IntentClassifier
from backend.consts.schemas import ActionResult, GraphNode
from backend.graph.context import GraphContext
from backend.graph.nodes import (
    AgentLoopNode, ClassifyNode, DecisionNode, FactsNode, FallbackNode, Node,
    RouterNode, ToolNode,
)
from backend.tools.tools import Tools


class IntentGraph:
    def __init__(self, tools: Tools, ai: LLMService, classifier: IntentClassifier, voice_language: str | None = None):
        """Speech is now driven by the agent itself via :class:`SpeakTool`
        registered in :class:`Tools`. ``voice_language`` is forwarded to the
        prompt so the agent knows which language to use in ``speak()`` calls."""
        self._nodes: dict[GraphNode, Node] = {
            GraphNode.ROUTER: RouterNode(),
            GraphNode.DECIDE: DecisionNode(),
            GraphNode.CLASSIFY: ClassifyNode(classifier),
            GraphNode.FACTS: FactsNode(tools),
            GraphNode.LLM: AgentLoopNode(ai, tools, voice_language=voice_language),
            GraphNode.EXECUTE: ToolNode(tools),
            GraphNode.FALLBACK: FallbackNode(),
        }

    def run(self, text: str) -> ActionResult:
        ctx = GraphContext(text=text)
        node: GraphNode | None = GraphNode.ROUTER
        while node is not None:
            node = self._nodes[node].run(ctx)
        return ctx.result or ActionResult(ok=False, message="Sin resultado")
