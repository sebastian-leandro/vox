"""Decision-graph node identifiers — keys of the IntentGraph._nodes map."""

from __future__ import annotations

from enum import StrEnum


class GraphNode(StrEnum):
    ROUTER = "router"        # entry: transcribed text -> Intent (deterministic)
    DECIDE = "decide"        # gate: confident enough to execute?
    CLASSIFY = "classify"    # low confidence -> classify intent (pick candidate tools)
    FACTS = "facts"          # gather the candidate tools' runtime facts (not memory) for the LLM
    LLM = "llm"              # LLM resolves text + tools + facts -> Intent
    EXECUTE = "execute"      # terminal: run the tool
    FALLBACK = "fallback"    # terminal: not understood (even by the LLM)
