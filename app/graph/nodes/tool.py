"""ToolNode — terminal for the deterministic path (router → DECIDE → EXECUTE).

Unused while the router is disabled, kept here so reactivating the
deterministic shortcut doesn't require re-implementing this branch."""

from __future__ import annotations

from app.consts.schemas import GraphNode
from app.graph.base import Node
from app.graph.context import GraphContext
from app.tools.tools import Tools


class ToolNode(Node):
    def __init__(self, tools: Tools):
        self._tools = tools

    def run(self, ctx: GraphContext) -> GraphNode | None:
        intent = ctx.intent
        assert intent is not None  # only reached with a resolved intent
        ctx.result = self._tools.run(intent.tool, intent.args)
        return None
