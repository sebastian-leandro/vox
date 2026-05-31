"""BrightnessTool — change display brightness.

Delegates to ``platform.brightness`` (Linux: kscreen-doctor + brightnessctl
fallback; macOS: brew `brightness`). Action surface mirrors VolumeTool minus
mute (no such thing for brightness)."""

from __future__ import annotations

from backend.consts.command.tools import SYSTEM_TOOLS_BY_KEY
from backend.consts.schemas import ActionResult, ToolDefinition, ToolsEnum
from backend.platform import Platform
from backend.tools.base import Tool

_ACTIONS = ("set", "delta")


class BrightnessTool(Tool):
    name = ToolsEnum.SET_BRIGHTNESS
    _spec = SYSTEM_TOOLS_BY_KEY["set_brightness"]

    def __init__(self, platform: Platform):
        self._platform = platform

    def run(self, args: dict[str, str]) -> ActionResult:
        action = str(args.get("action", "")).strip().lower()
        if action not in _ACTIONS:
            return ActionResult(ok=False, message=f"action requerida: {' | '.join(_ACTIONS)}")

        raw = args.get("value", args.get("level" if action == "set" else "delta"))
        if raw is None or raw == "":
            return ActionResult(ok=False, message=f"action={action} requiere `value` (entero)")
        try:
            value = int(str(raw).strip())
        except ValueError:
            return ActionResult(ok=False, message=f"`value` debe ser entero, recibí: {raw!r}")

        bright = self._platform.brightness
        if action == "set":
            return bright.set_level(value)
        return bright.set_delta(value)

    def describe(self) -> ToolDefinition:
        return ToolDefinition(
            name=self.name.value,
            description=self._spec.description,
            parameters={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": list(_ACTIONS),
                        "description": "set = fijar nivel absoluto (0-100); delta = +/- relativo.",
                    },
                    "value": {
                        "type": "integer",
                        "description": "Nivel 0..100 (action=set) o delta -100..+100 (action=delta).",
                    },
                },
                "required": ["action", "value"],
            },
        )

    def facts(self) -> str:
        return self._platform.brightness.facts()
