"""IntentClassifier — minimal LLM caller for forced-function-call requests.

This class is the **transport layer** for the classifier: one method
(:meth:`call`) that takes already-built messages + a tool schema + a forced
``tool_choice`` and returns the parsed JSON arguments of the (single) tool the
model invoked.

It does NOT know about :class:`IntentEnum`, the prompt structure, or any
domain category. The prompt lives in :mod:`backend.prompts.classify`; the
orchestration (assemble messages, parse domain values) lives in
:class:`backend.graph.nodes.classify.ClassifyNode`.

Keep-alive: forwarded as ``extra_body.keep_alive`` so Ollama releases the
small classifier model from VRAM after the configured idle window (OpenAI
ignores unknown fields).
"""

from __future__ import annotations

import json
from typing import Any

from backend.consts.command.ai import AI_TEMPERATURE, CLASSIFIER_TIMEOUT_SECONDS


class IntentClassifier:
    """Forced-tool-call transport. Single public method: :meth:`call`."""

    def __init__(self, client: Any, model: str, keep_alive: str | None = None):
        self._client = client
        self._model = model
        self._keep_alive = keep_alive

    def call(self, messages: list[dict[str, str]],
             tools: list[dict[str, Any]],
             tool_choice: dict[str, Any]) -> dict[str, Any] | None:
        """Make one chat-completions call forcing the given tool_choice. Returns
        the parsed JSON arguments of the tool the model invoked, or ``None`` on
        any failure (timeout, exception, missing tool_call, JSON parse error).

        The caller decides what those args mean — this method is generic."""
        if not messages:
            return None

        kwargs: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "tools": tools,
            "tool_choice": tool_choice,
            "temperature": AI_TEMPERATURE,
            "timeout": CLASSIFIER_TIMEOUT_SECONDS,
        }
        if self._keep_alive is not None:
            kwargs["extra_body"] = {"keep_alive": self._keep_alive}

        try:
            response = self._client.chat.completions.create(**kwargs)
        except Exception as e:                       # noqa: BLE001 (best-effort)
            print(f"[!] Classifier failed: {e}")
            return None

        return _extract_tool_args(response)


def _extract_tool_args(response: Any) -> dict[str, Any] | None:
    """Pull the JSON arguments the classifier emitted.

    Primary path: the model honoured ``tool_choice`` and produced a
    ``tool_calls[0]`` with the JSON in ``function.arguments``.

    Fallback path: small models (qwen3:0.6b in particular) sometimes ignore
    the forced ``tool_choice`` and emit the JSON directly in ``content``,
    occasionally wrapped in ```json fences. We parse that too — the structure
    is identical, so the downstream consumer doesn't care which path produced it.
    """
    try:
        message = response.choices[0].message
    except (AttributeError, IndexError):
        return None

    # 1) Function-call path
    tool_calls = getattr(message, "tool_calls", None) or []
    if tool_calls:
        try:
            return json.loads(tool_calls[0].function.arguments or "{}")
        except (json.JSONDecodeError, TypeError, AttributeError):
            pass     # fall through to content path

    # 2) Content path — small models leak the JSON into the text channel
    content = (getattr(message, "content", None) or "").strip()
    if not content:
        return None
    # Strip code fences (```json ... ``` or ``` ... ```)
    if content.startswith("```"):
        content = content.strip("`").strip()
        if content.lower().startswith("json"):
            content = content[4:].lstrip()
    try:
        parsed = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return None
    return parsed if isinstance(parsed, dict) else None
