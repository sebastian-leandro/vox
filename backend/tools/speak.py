"""SpeakTool — let the agent talk to the user.

This is the *agent's voice*: the LLM decides when something is worth saying
out loud and emits a tool_call with the exact words. Hardcoded pre/post
phrases are gone — the model has full control of the narrative.

Design notes:
- Non-blocking: enqueue + return immediately. The SpeechQueue worker plays
  the audio asynchronously. This is what lets the agent invoke ``speak``
  in parallel with another tool (e.g. ``speak("tomando captura") +
  screenshot(...)``) so the voice plays while the other tool runs.
- Always available: registered in :data:`ALWAYS_AVAILABLE_TOOLS` so the LLM
  can narrate any flow.
"""

from __future__ import annotations

from backend.consts.command.tools import SYSTEM_TOOLS_BY_KEY
from backend.consts.schemas import ActionResult, ToolDefinition, ToolsEnum
from backend.platform import Platform
from backend.tools.base import Tool
from backend.tts.base import SpeechQueue

_MAX_TEXT = 600     # safety cap: never enqueue runaway monologues


class SpeakTool(Tool):
    name = ToolsEnum.SPEAK
    _spec = SYSTEM_TOOLS_BY_KEY["speak"]

    def __init__(self, platform: Platform, speech: SpeechQueue):
        # platform kept for symmetry; speech is the real dependency.
        self._platform = platform
        self._speech = speech

    def run(self, args: dict[str, str]) -> ActionResult:
        text = str(args.get("text", "")).strip()
        if not text:
            return ActionResult(ok=False, message="speak requiere `text`")
        if len(text) > _MAX_TEXT:
            text = text[:_MAX_TEXT].rstrip() + "…"
        self._speech.say(text)
        # Tool result message is what the LLM sees on its next turn — short
        # and factual, so the model doesn't try to re-explain what it said.
        return ActionResult(ok=True, message=f"(dicho: {text})")

    def describe(self) -> ToolDefinition:
        return ToolDefinition(
            name=self.name.value,
            description=self._spec.description,
            parameters={
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": (
                            "Lo que querés decirle al usuario, en su idioma. "
                            "Corto, natural, humano. Podés invocar esta tool en "
                            "paralelo con otras tools del mismo turno."
                        ),
                    },
                },
                "required": ["text"],
            },
        )
