"""RouterNode — deterministic match: text → Intent (or None).

Today this is gated off (``resolve()`` returns None) until a more robust matcher
is in place. The node and its tests are kept around so the deterministic path
can be reactivated without re-wiring the graph."""

from __future__ import annotations

from app.consts.schemas import GraphNode
from app.graph.base import Node
from app.graph.context import GraphContext
from app.router.router import resolve


class RouterNode(Node):
    def run(self, ctx: GraphContext) -> GraphNode | None:
        ctx.intent = resolve(ctx.text)
        return GraphNode.DECIDE
