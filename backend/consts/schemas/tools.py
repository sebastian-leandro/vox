"""Tool-layer schemas — the closed catalogue + every dataclass that travels
through the tool dispatch pipeline.

Three rings:
  - :class:`ToolsEnum`        — the catalogue (one member per capability).
  - :class:`AppSpec` / :class:`SystemToolSpec` — per-tool data records.
  - :class:`Intent` / :class:`ActionResult` / :class:`ToolDefinition` /
    :class:`ToolCall` — runtime envelopes (resolution / outcome / schema).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

_HOME = str(Path.home())


# ------------------------------------------------------------- catalogue enum
class ToolsEnum(StrEnum):
    OPEN_APP = "open_app"
    GREP = "grep"
    FIND = "find"
    LIST_PROCESSES = "list_processes"
    WHICH = "which"
    # Fase 2: hardware/device + media
    SET_VOLUME = "set_volume"
    SET_BRIGHTNESS = "set_brightness"
    SCREENSHOT = "screenshot"
    # Fase 5: comunicación con el usuario (voz)
    SPEAK = "speak"
    # Fase 2.5: LOCK_SCREEN, ACTIVE_WINDOW_INFO, ...


# ---------------------------------------------------------- per-tool data records
@dataclass(frozen=True, slots=True)
class AppSpec:
    key: str                                # canonical id
    label: str                              # human name for feedback
    aliases: tuple[str, ...]                # spoken forms (lowercase, no accents)
    linux: tuple[str, ...]                  # launch argv on Linux
    macos: tuple[str, ...]                  # launch argv on macOS
    profile_arg: str | None = None
    profiles: dict[str, str] = field(default_factory=dict)

    def resolve_profile(self, spoken: str | None) -> str | None:
        if not spoken:
            return None
        return self.profiles.get(spoken.strip().lower(), spoken.strip())

    def command(self, os_name: str, profile: str | None) -> list[str]:
        """Full launch argv for the current OS, with optional profile flag."""
        argv = list(self.macos if os_name == "darwin" else self.linux)
        value = self.resolve_profile(profile)
        if value and self.profile_arg:
            if self.profile_arg.endswith("="):
                argv.append(f"{self.profile_arg}{value}")
            else:
                argv += [self.profile_arg, value]
        return argv


@dataclass(frozen=True, slots=True)
class SystemToolSpec:
    """Minimal data per system tool. The Tool implementation (in app/tools/) owns
    the schema and the safety validation; this just records identity, the
    underlying binary, and a generous per-tool timeout."""
    key: str               # matches the ToolsEnum value (e.g. "grep")
    label: str             # human-readable name
    binary: str            # canonical binary (informational for device/media)
    description: str       # one-line description shown to the LLM
    timeout_seconds: float = 10.0


# ---------------------------------------------------------- runtime envelopes
@dataclass(frozen=True, slots=True)
class Intent:
    """What the router (or, later, the LLM) understood from transcribed text:
    which tool to run and with what args. `confidence`/`source` let the graph
    decide whether to execute or fall back."""
    tool: ToolsEnum
    args: dict[str, str] = field(default_factory=dict)
    confidence: float = 0.0
    source: str = "router"            # "router" | "llm"
    raw_text: str = ""


@dataclass(frozen=True, slots=True)
class ActionResult:
    """Outcome of running a tool — human-readable feedback for UI/notify."""
    ok: bool
    message: str


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    """Provider-agnostic description of a tool for the LLM. Each AI backend
    serialises this to its own function-calling format."""
    name: str               # matches the tool's ToolsEnum value
    description: str
    parameters: dict        # JSON Schema of the args object


@dataclass(frozen=True, slots=True)
class ToolCall:
    """A tool the LLM chose to invoke (parsed back from the model's output)."""
    tool: ToolsEnum
    args: dict[str, str]


@dataclass(frozen=True, slots=True)
class ToolsDefinition:
    """A pair (definition + call) used by some legacy code paths."""
    tool_definition: ToolDefinition
    tool_call: ToolCall
