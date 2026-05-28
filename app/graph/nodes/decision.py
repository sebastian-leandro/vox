"""DecisionNode — gate between the deterministic path and the LLM path.

A confident match goes straight to EXECUTE; anything below the threshold (or
no match at all) hands off to CLASSIFY → FACTS → LLM."""

from __future__ import annotations

from app.consts.command.graph import INTENT_CONFIDENCE_THRESHOLD
from app.consts.schemas import GraphNode
from app.graph.base import Node
from app.graph.context import GraphContext


class DecisionNode(Node):
    def run(self, ctx: GraphContext) -> GraphNode | None:
        intent = ctx.intent
        if intent is not None and intent.confidence >= INTENT_CONFIDENCE_THRESHOLD:
            return GraphNode.EXECUTE
        return GraphNode.CLASSIFY
