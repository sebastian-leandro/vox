"""Tools — registry + dispatcher of every capability.

Replaces the old executor: each Tool runs itself; Tools routes a ToolsEnum to
its implementation and holds the allowlist (an unknown tool is rejected, never
run). Registering a new capability = adding its Tool to the tuple below.
"""

from __future__ import annotations

from backend.consts.command.tools import ALWAYS_AVAILABLE_TOOLS
from backend.consts.schemas import ActionResult, ToolDefinition, ToolsEnum
from backend.platform import Platform
from backend.tools.apps import AppsTool
from backend.tools.base import Tool
from backend.tools.device.brightness import BrightnessTool
from backend.tools.device.volume import VolumeTool
from backend.tools.media.screenshot import ScreenshotTool
from backend.tools.speak import SpeakTool
from backend.tools.system.find import FindTool
from backend.tools.system.grep import GrepTool
from backend.tools.system.list_processes import ListProcessesTool
from backend.tools.system.which import WhichTool
from backend.tts.base import SpeechQueue


class Tools:
    def __init__(self, platform: Platform, speech: SpeechQueue | None = None):
        """``speech`` is the SpeechQueue used by :class:`SpeakTool`. When None
        (e.g. headless tests), SpeakTool is *not* registered — the LLM doesn't
        see a tool it can't actually use."""
        self._platform = platform
        registered: list[Tool] = [
            AppsTool(platform),
            # System / read-only (always available)
            GrepTool(platform),
            FindTool(platform),
            ListProcessesTool(platform),
            WhichTool(platform),
            # Device / action (gated by intent)
            VolumeTool(platform),
            BrightnessTool(platform),
            # Media / action (gated by intent)
            ScreenshotTool(platform),
        ]
        if speech is not None:
            registered.append(SpeakTool(platform, speech))
        self._tools: dict[ToolsEnum, Tool] = {t.name: t for t in registered}

    @property
    def platform(self) -> Platform:
        """The platform — used by the prompt builder for OS info."""
        return self._platform

    def run(self, tool: ToolsEnum, args: dict[str, str]) -> ActionResult:
        impl = self._tools.get(tool)
        if impl is None:
            return ActionResult(ok=False, message=f"Tool no disponible: {tool}")
        return impl.run(args)

    def definitions(self, tools: tuple[ToolsEnum, ...] | None = None) -> list[ToolDefinition]:
        """Catalogue for the LLM. With `tools`, only those (gating); else all."""
        return [tool.describe() for tool in self._select(tools)]

    def facts(self, tools: tuple[ToolsEnum, ...] | None = None) -> str:
        """Concatenated runtime facts of the given tools (gating); else all."""
        return "\n".join(c for c in (t.facts() for t in self._select(tools)) if c)

    def _select(self, tools: tuple[ToolsEnum, ...] | None) -> list[Tool]:
        """Tools selected for this turn. System tools in ALWAYS_AVAILABLE_TOOLS
        are merged in always (read-only system inspection works for every intent)."""
        if tools is None:
            return list(self._tools.values())
        keys: list[ToolsEnum] = list(dict.fromkeys((*tools, *ALWAYS_AVAILABLE_TOOLS)))
        return [self._tools[k] for k in keys if k in self._tools]
