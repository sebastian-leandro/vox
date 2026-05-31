"""Unified schemas — every class / enum / dataclass that travels across the
project, in one place, segmented by domain file.

Public API (flat): ``from backend.consts.schemas import IntentEnum, ToolsEnum, ...``.

Anything that's *data* (literals, dicts, tuples, frozensets) stays in its
domain module under :mod:`backend.consts` — those modules import the types they
need from here.
"""

from backend.consts.schemas.ai import AIBackend, ChatResponse, ChatToolCall
from backend.consts.schemas.graph import GraphNode
from backend.consts.schemas.intents import IntentEnum
from backend.consts.schemas.platform import OSNames
from backend.consts.schemas.state import SystemState
from backend.consts.schemas.tools import (
    ActionResult,
    AppSpec,
    Intent,
    SystemToolSpec,
    ToolCall,
    ToolDefinition,
    ToolsDefinition,
    ToolsEnum,
)

__all__ = [
    # ai
    "AIBackend", "ChatResponse", "ChatToolCall",
    # graph
    "GraphNode",
    # intents
    "IntentEnum",
    # platform
    "OSNames",
    # state (runtime activity of the assistant — for the Pill + future UI)
    "SystemState",
    # tools (catalogue + records + envelopes)
    "ToolsEnum", "AppSpec", "SystemToolSpec",
    "Intent", "ActionResult", "ToolDefinition", "ToolCall", "ToolsDefinition",
]
