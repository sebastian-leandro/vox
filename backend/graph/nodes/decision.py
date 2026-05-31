"""DecisionNode — gate between the deterministic path and the LLM path.

A confident match goes straight to EXECUTE; anything below the threshold (or
no match at all) hands off to CLASSIFY → FACTS → LLM."""

from __future__ import annotations

from backend.consts.command.graph import INTENT_CONFIDENCE_THRESHOLD
from backend.consts.schemas import GraphNode
from backend.graph.base import Node
from backend.graph.context import GraphContext


class DecisionNode(Node):
    def run(self, ctx: GraphContext) -> GraphNode | None:
        intent = ctx.intent
        if intent is not None and intent.confidence >= INTENT_CONFIDENCE_THRESHOLD:
            return GraphNode.EXECUTE
        return GraphNode.CLASSIFY
