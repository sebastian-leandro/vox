"""Shared OpenAI-protocol call. Both Ollama (local) and OpenAI speak it, so the
two backends differ only in how they build the client — not in how they call it.

This layer is *transport only*: it does not build prompts and it does not loop.
The system prompt is assembled in app/prompts/, and the agentic loop lives in
the graph (AgentLoopNode). Here we just shuttle messages through the API and
parse the response into our provider-agnostic ChatResponse.
"""

from __future__ import annotations

import json
from typing import Any

from app.consts.command.ai import AI_TEMPERATURE, AI_TIMEOUT_SECONDS
from app.consts.schemas import ToolsEnum
from app.consts.schemas import ChatResponse, ChatToolCall, ToolDefinition


def to_openai_tools(tools: list[ToolDefinition]) -> list[dict[str, Any]]:
    """Serialise our provider-agnostic ToolDefinitions to OpenAI's function format."""
    return [
        {
            "type": "function",
            "function": {
                "name": t.name,
                "description": t.description,
                "parameters": t.parameters,
            },
        }
        for t in tools
    ]


def chat_via_openai(client: Any, model: str, messages: list[dict],
                    tools: list[ToolDefinition],
                    tool_choice: str = "auto",
                    keep_alive: str | None = None) -> ChatResponse:
    """One chat-completions round-trip. Parses the response into ChatResponse;
    unknown tool names are dropped (never propagated as a runnable call).

    ``keep_alive`` is forwarded as ``extra_body.keep_alive`` (Ollama-only field;
    OpenAI ignores unknown fields). Keeping the agent model hot between turns
    avoids paying the cold-load cost on the first user command after pre-warm."""
    print("\n========== Messages sent ==========")
    for m in messages:
        role = m.get("role", "?")
        content = m.get("content") or ""
        tool_calls = m.get("tool_calls") or []
        tool_call_id = m.get("tool_call_id")
        header = f"---- [{role}]" + (f" tool_call_id={tool_call_id}" if tool_call_id else "") + " ----"
        print(header)
        if content:
            print(content)
        for tc in tool_calls:
            print(f"  <tool_call id={tc['id']}> {tc['function']['name']}({tc['function']['arguments']})")
    print("====================================")

    kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": AI_TEMPERATURE,
        "timeout": AI_TIMEOUT_SECONDS,
    }
    if tools:
        kwargs["tools"] = to_openai_tools(tools)
        kwargs["tool_choice"] = tool_choice
    if keep_alive is not None:
        kwargs["extra_body"] = {"keep_alive": keep_alive}

    response = client.chat.completions.create(**kwargs)
    message = response.choices[0].message
    content = (message.content or "").strip()

    parsed_calls: list[ChatToolCall] = []
    for tc in (getattr(message, "tool_calls", None) or []):
        try:
            tool = ToolsEnum(tc.function.name)
        except ValueError:
            continue                       # model hallucinated a tool name
        try:
            args = json.loads(tc.function.arguments or "{}")
        except (json.JSONDecodeError, TypeError):
            args = {}
        parsed_calls.append(ChatToolCall(
            id=tc.id,
            tool=tool,
            args={k: str(v) for k, v in args.items()},
        ))

    return ChatResponse(content=content, tool_calls=tuple(parsed_calls))
