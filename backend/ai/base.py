"""LLM service abstraction.

Single low-level method: ``chat(messages, tools, tool_choice)`` — one round-trip
to the model. The ReAct loop (call → run tools → feed results back → call again)
lives in the graph (AgentLoopNode), not here. Two concrete backends implement
this: LocalLLM (Ollama, no key) and OpenAILLM (external, key required).
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from backend.consts.schemas import ChatResponse, ToolDefinition


class LLMService(ABC):
    @abstractmethod
    def chat(self, messages: list[dict], tools: list[ToolDefinition],
             tool_choice: str = "auto") -> ChatResponse:
        """One chat-completions round-trip. ``messages`` is the full history
        for this turn (system + user + accumulated tool calls/results). The
        returned ChatResponse may contain text content, tool_calls, or both."""
