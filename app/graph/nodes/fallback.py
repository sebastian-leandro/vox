"""FallbackNode — terminal for unresolved commands.

Reached when neither the deterministic router nor the LLM produced something
to execute. Returns a user-visible "not understood" message so the UI can
surface it."""

from __future__ import annotations

from app.consts.schemas import GraphNode
from app.consts.schemas import ActionResult
from app.graph.base import Node
from app.graph.context import GraphContext


class FallbackNode(Node):
    def run(self, ctx: GraphContext) -> GraphNode | None:
        text = ctx.text.strip()
        ctx.result = ActionResult(
            ok=False,
            message=f'No entendí: "{text}"' if text else "No entendí el comando",
        )
        return None
