"""WhichTool — locate a binary in PATH.

Safety: the binary name is restricted to ``alphanumeric + - _ + .``. This
rejects flag-injection (anything starting with ``-``) and path components
(anything with ``/``), so ``which`` can only be asked for actual binary names.
"""

from __future__ import annotations

import subprocess

from backend.consts.command.tools import SYSTEM_TOOLS_BY_KEY
from backend.consts.schemas import ToolsEnum
from backend.consts.schemas import ActionResult, ToolDefinition
from backend.platform import Platform
from backend.tools.base import Tool

_NAME_ALLOWED_EXTRA = frozenset("-_+.")


class WhichTool(Tool):
    name = ToolsEnum.WHICH
    _spec = SYSTEM_TOOLS_BY_KEY["which"]

    def __init__(self, platform: Platform):
        self._platform = platform

    def run(self, args: dict[str, str]) -> ActionResult:
        binary_name = args.get("name", "").strip()
        if not binary_name:
            return ActionResult(ok=False, message="which requiere `name`")

        if binary_name.startswith("-") or not all(c.isalnum() or c in _NAME_ALLOWED_EXTRA for c in binary_name):
            return ActionResult(ok=False, message=f"Nombre con caracteres inválidos: {binary_name}")

        argv = [self._spec.binary, binary_name]
        try:
            result = subprocess.run(argv, capture_output=True, text=True, timeout=self._spec.timeout_seconds)
        except subprocess.TimeoutExpired:
            return ActionResult(ok=False, message=f"which timed out ({self._spec.timeout_seconds}s)")
        except FileNotFoundError:
            return ActionResult(ok=False, message="which no está instalado")

        if result.returncode == 0:
            return ActionResult(ok=True, message=result.stdout.strip() or f"(sin path: {binary_name})")
        return ActionResult(ok=False, message=f"No encontrado: {binary_name}")

    def describe(self) -> ToolDefinition:
        return ToolDefinition(
            name=self.name.value,
            description=self._spec.description,
            parameters={
                "type": "object",
                "properties": {
                    "name": {"type": "string",
                             "description": "Nombre del binario a localizar (sin path)."},
                },
                "required": ["name"],
            },
        )
