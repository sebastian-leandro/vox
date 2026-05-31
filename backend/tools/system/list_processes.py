"""ListProcessesTool — list running processes, with an optional name filter.

Read-only, no path involved. The filter is applied in-process (substring on the
ps output), so the LLM can't sneak ps flags via the filter argument.
"""

from __future__ import annotations

import subprocess

from backend.consts.command.tools import SYSTEM_TOOLS_BY_KEY
from backend.consts.schemas import ToolsEnum
from backend.consts.schemas import ActionResult, ToolDefinition
from backend.platform import Platform
from backend.tools.base import Tool

_OUTPUT_LIMIT = 4000


class ListProcessesTool(Tool):
    name = ToolsEnum.LIST_PROCESSES
    _spec = SYSTEM_TOOLS_BY_KEY["list_processes"]

    def __init__(self, platform: Platform):
        self._platform = platform

    def run(self, args: dict[str, str]) -> ActionResult:
        name_filter = args.get("filter", "").strip().lower()
        argv = [self._spec.binary, "-eo", "pid,user,pcpu,pmem,comm"]

        try:
            result = subprocess.run(argv, capture_output=True, text=True, timeout=self._spec.timeout_seconds)
        except subprocess.TimeoutExpired:
            return ActionResult(ok=False, message=f"ps timed out ({self._spec.timeout_seconds}s)")
        except FileNotFoundError:
            return ActionResult(ok=False, message="ps no está instalado")

        if result.returncode != 0:
            return ActionResult(ok=False, message=(result.stderr or "ps falló").strip()[:500])

        lines = result.stdout.splitlines()
        if name_filter and lines:
            header = lines[0]
            matched = [ln for ln in lines[1:] if name_filter in ln.lower()]
            lines = [header] + (matched or ["(sin coincidencias)"])

        out = "\n".join(lines)[:_OUTPUT_LIMIT]
        return ActionResult(ok=True, message=out)

    def describe(self) -> ToolDefinition:
        return ToolDefinition(
            name=self.name.value,
            description=self._spec.description,
            parameters={
                "type": "object",
                "properties": {
                    "filter": {"type": "string",
                               "description": "Substring case-insensitive para filtrar por nombre. Vacío = todos."},
                },
                "required": [],
            },
        )
