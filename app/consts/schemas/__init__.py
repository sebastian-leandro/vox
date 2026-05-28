"""Unified schemas — every class / enum / dataclass that travels across the
project, in one place, segmented by domain file.

Public API (flat): ``from app.consts.schemas import IntentEnum, ToolsEnum, ...``.

Anything that's *data* (literals, dicts, tuples, frozensets) stays in its
domain module under :mod:`app.consts` — those modules import the types they
need from here.
"""

from app.consts.schemas.ai import AIBackend, ChatResponse, ChatToolCall
from app.consts.schemas.graph import GraphNode
from app.consts.schemas.intents import IntentEnum
from app.consts.schemas.platform import OSNames
from app.consts.schemas.state import SystemState
from app.consts.schemas.tools import (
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
