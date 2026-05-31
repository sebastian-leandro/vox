"""Concrete LLM backends. Both speak the OpenAI protocol; they differ only in
how they build the client.

  - LocalLLM:  Ollama (no API key, runs on the user's machine).
  - OpenAILLM: external (requires OPENAI_API_KEY).

The agent loop (call → tools → results → call) lives in graph/AgentLoopNode.
Backends only expose `chat()`, one round-trip at a time.
"""

from __future__ import annotations

from backend.ai._client import chat_via_openai
from backend.ai.base import LLMService
from backend.consts.schemas import ChatResponse, ToolDefinition


class LocalLLM(LLMService):
    def __init__(self, base_url: str, model: str, keep_alive: str | None = None):
        from openai import OpenAI  # lazy: only when the local backend is used
        self._client = OpenAI(base_url=base_url, api_key="ollama")  # placeholder key
        self._model = model
        self._keep_alive = keep_alive

    def chat(self, messages: list[dict], tools: list[ToolDefinition],
             tool_choice: str = "auto") -> ChatResponse:
        return chat_via_openai(self._client, self._model, messages, tools,
                               tool_choice, keep_alive=self._keep_alive)


class OpenAILLM(LLMService):
    def __init__(self, model: str, api_key: str):
        from openai import OpenAI  # lazy: only when the external backend is used
        self._client = OpenAI(api_key=api_key)
        self._model = model

    def chat(self, messages: list[dict], tools: list[ToolDefinition],
             tool_choice: str = "auto") -> ChatResponse:
        return chat_via_openai(self._client, self._model, messages, tools, tool_choice)
