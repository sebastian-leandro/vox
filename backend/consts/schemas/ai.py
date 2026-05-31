"""AI-layer schemas — backend selector + chat envelope dataclasses.

Provider-agnostic: both Ollama (local) and OpenAI (remote) serialise into the
same :class:`ChatResponse` / :class:`ChatToolCall` shapes."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from backend.consts.schemas.tools import ToolsEnum


class AIBackend(StrEnum):
    LOCAL = "local"      # default — no key, runs locally (GPU or CPU)
    OPENAI = "openai"    # external — requires OPENAI_API_KEY


@dataclass(frozen=True, slots=True)
class ChatToolCall:
    """One tool the LLM asked to invoke during a chat turn. `id` is the OpenAI
    tool_call_id and must travel with the tool result so the model can match
    them on the next turn."""
    id: str
    tool: ToolsEnum
    args: dict[str, str]


@dataclass(frozen=True, slots=True)
class ChatResponse:
    """One assistant turn: optional text content + zero-or-more tool calls.
    Empty content + empty tool_calls means 'the model had nothing to say'."""
    content: str = ""
    tool_calls: tuple[ChatToolCall, ...] = ()
