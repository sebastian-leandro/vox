"""Node ABC.

A node is a self-contained step of the decision graph: it mutates the
``GraphContext`` and returns the next node to visit (or ``None`` to terminate).
Concrete nodes live under :mod:`backend.graph.nodes`.

Testability: every node should be instantiable with its real deps (LLM, Tools,
...) and exercised by handing it a fresh ``GraphContext`` and asserting on the
mutation + the returned next-node id."""

from __future__ import annotations

from abc import ABC, abstractmethod

from backend.consts.schemas import GraphNode
from backend.graph.context import GraphContext


class Node(ABC):
    @abstractmethod
    def run(self, ctx: GraphContext) -> GraphNode | None:
        """Mutate ctx; return the next node id, or None when terminal."""
