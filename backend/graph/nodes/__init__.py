"""Concrete graph nodes — one class per file under this package.

Re-exported flat so consumers can keep ``from backend.graph.nodes import Node,
RouterNode, ...`` after the split. The ABC ``Node`` lives in
:mod:`backend.graph.base` (lifted out so the graph package has a single, stable
contract that the nodes depend on)."""

from backend.graph.base import Node
from backend.graph.nodes.agent_loop import AgentLoopNode
from backend.graph.nodes.classify import ClassifyNode
from backend.graph.nodes.decision import DecisionNode
from backend.graph.nodes.facts import FactsNode
from backend.graph.nodes.fallback import FallbackNode
from backend.graph.nodes.router import RouterNode
from backend.graph.nodes.tool import ToolNode

__all__ = [
    "Node",
    "RouterNode", "DecisionNode", "ClassifyNode",
    "FactsNode", "AgentLoopNode", "ToolNode", "FallbackNode",
]
