"""FactsNode — populate runtime facts for the candidate tools.

Tool-context, not memory — the GraphContext field is ``facts`` while
``memory`` is reserved for cross-turn user/assistant state."""

from __future__ import annotations

from backend.consts.schemas import GraphNode
from backend.graph.base import Node
from backend.graph.context import GraphContext
from backend.tools.tools import Tools


class FactsNode(Node):
    def __init__(self, tools: Tools):
        self._tools = tools

    def run(self, ctx: GraphContext) -> GraphNode | None:
        ctx.facts = self._tools.facts(ctx.candidate_tools)
        return GraphNode.LLM
