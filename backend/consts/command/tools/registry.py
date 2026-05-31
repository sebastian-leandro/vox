"""Tool-catalogue data — frozensets that gate what travels per turn.

The :class:`ToolsEnum` itself lives in :mod:`backend.consts.schemas.tools`; this
module exposes only the derived sets that the dispatcher reads."""

from __future__ import annotations

from backend.consts.schemas import ToolsEnum


AVAILABLE_TOOLS: frozenset[ToolsEnum] = frozenset(ToolsEnum)

# Tools that travel in every turn — the LLM can always inspect the system,
# independent of which intent was classified. Only READ-ONLY inspect tools
# belong here: action tools (set_volume, screenshot, etc.) must go through
# intent-based gating to avoid silent side-effects on unrelated turns.
ALWAYS_AVAILABLE_TOOLS: frozenset[ToolsEnum] = frozenset({
    ToolsEnum.GREP,
    ToolsEnum.FIND,
    ToolsEnum.LIST_PROCESSES,
    ToolsEnum.WHICH,
    # speak is read-only-side-effect (voice output). Always offered so the
    # agent can narrate any flow, regardless of which intent fired.
    ToolsEnum.SPEAK,
})

# Tools whose own ``result.message`` is already the right user-facing
# confirmation — no need for a second agent iteration to summarise. When the
# agent emits one of these + a parallel `speak()` AND the action succeeds,
# the AgentLoopNode short-circuits and surfaces the tool's result directly.
# Saves one LLM round-trip (5-10s) on the happy path of every action.
#
# Query tools (grep/find/ps/which) are NOT here: their results are raw dumps
# that need the agent's second iteration to summarise («found 200 files in .venv»).
EARLY_EXIT_TOOLS: frozenset[ToolsEnum] = frozenset({
    ToolsEnum.OPEN_APP,
    ToolsEnum.SET_VOLUME,
    ToolsEnum.SET_BRIGHTNESS,
    ToolsEnum.SCREENSHOT,
})
