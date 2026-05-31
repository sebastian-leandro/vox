"""VolumeTool — change system audio volume.

Delegates to ``platform.volume`` (Linux: wpctl, macOS: osascript). The Tool's
job is to validate args coming from the LLM and translate them into one of
three capability methods: set_level / set_delta / toggle_mute.
"""

from __future__ import annotations

from backend.consts.command.tools import SYSTEM_TOOLS_BY_KEY
from backend.consts.schemas import ActionResult, ToolDefinition, ToolsEnum
from backend.platform import Platform
from backend.tools.base import Tool

_ACTIONS = ("set", "delta", "mute_toggle")


class VolumeTool(Tool):
    name = ToolsEnum.SET_VOLUME
    _spec = SYSTEM_TOOLS_BY_KEY["set_volume"]

    def __init__(self, platform: Platform):
        self._platform = platform

    def run(self, args: dict[str, str]) -> ActionResult:
        action = str(args.get("action", "")).strip().lower()
        if action not in _ACTIONS:
            return ActionResult(ok=False, message=f"action requerida: {' | '.join(_ACTIONS)}")

        vol = self._platform.volume
        if action == "mute_toggle":
            return vol.toggle_mute()

        # set / delta both need an integer payload in 'value' (or 'level'/'delta')
        raw = args.get("value", args.get("level" if action == "set" else "delta"))
        if raw is None or raw == "":
            return ActionResult(ok=False, message=f"action={action} requiere `value` (entero)")
        try:
            value = int(str(raw).strip())
        except ValueError:
            return ActionResult(ok=False, message=f"`value` debe ser entero, recibí: {raw!r}")

        if action == "set":
            return vol.set_level(value)
        return vol.set_delta(value)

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
                        "description": "set = fijar nivel absoluto (0-100); delta = +/- relativo; mute_toggle = silenciar/des-silenciar.",
                    },
                    "value": {
                        "type": "integer",
                        "description": "Nivel 0..100 (action=set) o delta -100..+100 (action=delta). Ignorado en mute_toggle.",
                    },
                },
                "required": ["action"],
            },
        )

    def facts(self) -> str:
        return self._platform.volume.facts()
