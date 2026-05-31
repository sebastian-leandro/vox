"""Mutable state carried through the graph while routing one command."""

from __future__ import annotations

from dataclasses import dataclass, field

from backend.consts.schemas import IntentEnum
from backend.consts.schemas import ToolsEnum
from backend.consts.schemas import ActionResult, Intent


@dataclass(slots=True)
class GraphContext:
    text: str
    intent: Intent | None = None                       # the tool the LLM/Router picked (single)
    intents: list[IntentEnum] = field(default_factory=list)  # categories from ClassifyNode (multi)
    candidate_tools: tuple[ToolsEnum, ...] = ()        # union of intents → tools, fed to the LLM
    facts: str = ""                                    # tool-context (NOT memory)
    memory: str = ""                                   # Redis / vector-store recall (future)
    result: ActionResult | None = None
