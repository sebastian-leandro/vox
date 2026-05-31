"""Base class for tools.

A tool is an autonomous, independently-testable node: given args, it performs
one capability and returns an ActionResult. Tools never see audio or the router
— a test can instantiate one and call run() with args directly ("skip steps").
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from backend.consts.schemas import ToolsEnum
from backend.consts.schemas import ActionResult, ToolDefinition


class Tool(ABC):
    name: ToolsEnum  # set by each subclass; key under which Tools registers it

    @abstractmethod
    def run(self, args: dict[str, str]) -> ActionResult:
        """Perform the capability. Validate inputs against the allowlist here."""

    @abstractmethod
    def describe(self) -> ToolDefinition:
        """Schema shown to the LLM so it can call this tool (name + args)."""

    def facts(self) -> str:
        """Runtime facts the LLM needs to call this tool well (e.g. detected
        browser profiles, installed paths). Optional — empty when none apply.
        These are tool-context, not memory; `context`/`memory` is reserved for that."""
        return ""
