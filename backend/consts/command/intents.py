"""Intent-related data tables. Type (``IntentEnum``) lives in
:mod:`backend.consts.schemas.intents`.

The classifier runs first (``ClassifyNode``), produces a list of IntentEnum
(multi-intent allowed, "generous > restrictive"), and the FactsNode/AgentLoop
see only the union of tools those intents grant."""

from __future__ import annotations

from backend.consts.schemas import IntentEnum, ToolsEnum


# Intent → tools it grants. Read-only inspect tools (grep/find/ps/which) also
# travel via ALWAYS_AVAILABLE_TOOLS in the dispatcher; listing them here too is
# harmless (deduped on the way in) and makes the mapping self-contained.
INTENT_TOOLS: dict[IntentEnum, tuple[ToolsEnum, ...]] = {
    IntentEnum.SYSTEM_INTERVENTION: (
        ToolsEnum.GREP,
        ToolsEnum.FIND,
        ToolsEnum.LIST_PROCESSES,
        ToolsEnum.WHICH,
        ToolsEnum.SET_VOLUME,
        ToolsEnum.SET_BRIGHTNESS,
        ToolsEnum.SCREENSHOT,
    ),
    IntentEnum.APPLICATION_INTERVENTION: (
        ToolsEnum.OPEN_APP,
    ),
    IntentEnum.UNKNOWN: (),
}


# One-liner per intent in English — the classifier prompt is English on purpose
# (small models are far more accurate at instruction-following in English).
INTENT_DESCRIPTIONS: dict[IntentEnum, str] = {
    IntentEnum.SYSTEM_INTERVENTION: (
        "OS-level operations: changing volume, changing brightness, taking "
        "screenshots, searching files in the user's home, listing processes, "
        "locating binaries. Anything that reads or modifies the operating "
        "system rather than launching an app."
    ),
    IntentEnum.APPLICATION_INTERVENTION: (
        "Launching applications: opening a browser, opening an editor, "
        "opening an app with a specific profile. Only when the user is "
        "starting/switching an app, NOT when they ask the OS to do something."
    ),
    IntentEnum.UNKNOWN: (
        "The command doesn't fit any other category."
    ),
}
