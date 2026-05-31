"""AgentLoopNode — ReAct loop: LLM emits tool_calls, we run them, feed results
back, and iterate until the model returns a text answer (or we hit the cap).

Output policy mirrors the prompt's behaviour block:
  - Simple actions (open app, set volume): the model usually emits a
    tool_call and no follow-up text. We surface the tool's ActionResult.
  - Queries (search, list, count): the model invokes tools, then emits a
    text response interpreting the results. That text is what we surface.

Tool calls within a single iteration run in parallel via ThreadPoolExecutor;
the messages we feed back to the model preserve the emission order so the
``tool_call_id`` ↔ ``content`` pairing the API expects stays intact."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

from backend.ai.base import LLMService
from backend.consts.command.ai import AGENT_MAX_ITERATIONS
from backend.consts.command.tools import EARLY_EXIT_TOOLS
from backend.consts.schemas import ActionResult, GraphNode, Intent, ToolsEnum
from backend.graph.base import Node
from backend.graph.context import GraphContext
from backend.prompts.agent import AgentPrompt
from backend.tools.tools import Tools


class AgentLoopNode(Node):
    def __init__(self, ai: LLMService, tools: Tools, voice_language: str | None = None):
        """``voice_language`` (ISO 639-1, e.g. \"en\" or \"es\") tells the system
        prompt which language the agent should use when invoking the `speak`
        tool. It does NOT affect the final answer language — that follows the
        user's input."""
        self._ai = ai
        self._tools = tools
        self._voice_language = voice_language

    def run(self, ctx: GraphContext) -> GraphNode | None:
        definitions = self._tools.definitions(ctx.candidate_tools)
        prompt = AgentPrompt(
            prompt=ctx.text, tools=definitions,
            platform=self._tools.platform, facts=ctx.facts,
            voice_language=self._voice_language,
        )
        messages: list[dict] = [
            {"role": "system", "content": prompt.system_message()},
            {"role": "user",   "content": prompt.user_message()},
        ]
        last_tool_result: ActionResult | None = None
        speak_count = 0   # safety cap: a runaway model that keeps emitting
                          # speak() across iterations gets forced into text-only.

        for iteration in range(AGENT_MAX_ITERATIONS):
            is_last = iteration == AGENT_MAX_ITERATIONS - 1
            # Defensive termination: HARD RULES tell the model to stop after
            # one speak+action. If the model didn't listen and already emitted
            # 2+ speaks, force a text-only response so the loop ends here.
            force_text = speak_count >= 2
            tool_choice = "none" if (is_last or force_text) else "auto"

            try:
                response = self._ai.chat(messages, definitions, tool_choice)
            except Exception as e:
                print(f"[!] LLM chat failed at iter {iteration}: {e}")
                ctx.result = (last_tool_result or ActionResult(ok=False, message=f"LLM error: {e}"))
                return None

            # No tool_calls → final answer (or fallback to last tool message).
            if not response.tool_calls:
                ctx.result = _final_result(response.content, last_tool_result)
                return None

            # Reached the cap with the model still wanting tools — surface what
            # we have. Don't execute these last tool_calls (no iter left to read
            # their results, so they'd be silent side effects).
            if is_last:
                ctx.result = _final_result(response.content, last_tool_result)
                return None

            # Record what the assistant said + which tools it asked for, exactly
            # as the API expects on the next turn.
            messages.append({
                "role": "assistant",
                "content": response.content or None,
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.tool.value,
                            "arguments": json.dumps(tc.args),
                        },
                    }
                    for tc in response.tool_calls
                ],
            })
            # Count speak() invocations across iterations for the runaway guard.
            speak_count += sum(1 for tc in response.tool_calls if tc.tool == ToolsEnum.SPEAK)

            tool_results: dict[str, ActionResult] = {}
            with ThreadPoolExecutor(max_workers=max(1, len(response.tool_calls))) as ex:
                pending = [(tc, ex.submit(self._tools.run, tc.tool, tc.args))
                           for tc in response.tool_calls]
                for tc, future in pending:
                    last_tool_result = future.result()
                    tool_results[tc.id] = last_tool_result
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": last_tool_result.message,
                    })
            # Track the latest LLM-chosen intent for observability (the deterministic
            # router path uses ctx.intent; the agent path overwrites it here).
            tc0 = response.tool_calls[0]
            ctx.intent = Intent(tool=tc0.tool, args=tc0.args, confidence=1.0, source="llm", raw_text=ctx.text)

            # ---- early exit on simple actions -----------------------------
            # For action tools whose result.message is already self-explanatory
            # (open_app, set_volume, set_brightness, screenshot), skip the
            # second iteration: the action ran, and the tool's message is the
            # right final answer. Saves one whole LLM round-trip (5-10s).
            #
            # Speak in the same turn is preferred (the HARD RULES say so) but
            # NOT required — if the model skipped speak, we still early-exit,
            # because waiting another 10s for a redundant "done" text wastes
            # the user's time. The first action tool's message is the result.
            #
            # Errors or query tools (find/grep/...) fall through to iter 2 so
            # the agent can explain or summarise.
            if iteration == 0:
                action_calls = [tc for tc in response.tool_calls if tc.tool != ToolsEnum.SPEAK]
                all_early_exitable = bool(action_calls) and all(tc.tool in EARLY_EXIT_TOOLS for tc in action_calls)
                all_ok = all(tool_results[tc.id].ok for tc in action_calls)
                if all_early_exitable and all_ok:
                    primary = action_calls[0]
                    ctx.result = tool_results[primary.id]
                    return None

        # Should not reach this branch — the last-iter early-return covers it.
        ctx.result = _final_result("", last_tool_result)
        return None


def _final_result(text: str, last: ActionResult | None) -> ActionResult:
    """Pick what to show the user as the turn's outcome.

    Priority: the LLM's text response (if present) > the last tool's message >
    a generic 'no answer' fallback. The ok flag follows the last tool when we
    fall back to it, true otherwise (we got *something* from the model)."""
    text = (text or "").strip()
    if text:
        return ActionResult(ok=True, message=text)
    if last is not None:
        return last
    return ActionResult(ok=False, message="(sin respuesta)")
