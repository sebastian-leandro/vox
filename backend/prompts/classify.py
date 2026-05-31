"""System prompt for the intent-classification node.

Mirrors the shape of :class:`AgentPrompt`: builds the messages + the fake-tool
schema the small classifier model invokes via forced function-calling. The
classifier (``app/ai/classifier.py``) doesn't know about IntentEnum or
categories — it just makes the call with whatever this prompt assembles.

Memory hook is intentionally a stub: when conversation memory is wired up,
``_memory_block`` returns the recent-turn context to disambiguate vague
commands. For now it's empty.
"""

from __future__ import annotations

from typing import Any, Dict, List

from backend.consts.schemas import IntentEnum
from backend.prompts.utils import utils

# Single-tool name the classifier is forced to invoke. Lives here because both
# the prompt and the orchestrating node need to agree on it.
FAKE_TOOL_NAME = "classify_intents"


class ClassifyPrompt:
    """Builds the system + user messages + the fake-tool schema for the classifier LLM call. Pure data assembly — no LLM I/O here."""

    def __init__(self, prompt: str, intent_descriptions: Dict[IntentEnum, str], memory: str = ""):
        self.utils = utils
        self.prompt = prompt
        self.descriptions = intent_descriptions
        self.memory = memory

    # --- system blocks ---------------------------------------------------
    def identity_block(self) -> str:
        return self.utils.create_section({
            "title": "Identity and role",
            "body": (
                "You are an intent classifier. Your job is to map the user's "
                "command to one or more categories from a closed set, and "
                "invoke the `classify_intents` tool with the result."
            ),
        })

    def categories_block(self) -> str:
        items = [f"`{intent.value}`: {self.descriptions.get(intent, '')}" for intent in IntentEnum]
        return self.utils.create_section({
            "title": "Available categories",
            "body": "Choose one or more from this closed set:\n" + self.utils.create_list(items),
        })

    def memory_block(self) -> str:
        """Placeholder for future conversation memory. Returns empty string
        when there's no memory wired — keeps the prompt shape consistent."""
        if not self.memory:
            return ""
        return self.utils.create_section({
            "title": "Recent context",
            "body": self.memory,
        })

    def tool_call_block(self) -> str:
        return self.utils.create_section({
            "title": "How to answer",
            "body": (
                f"You MUST call the `{FAKE_TOOL_NAME}` tool with an `intents` "
                "array containing the matching category strings (drawn from "
                "the closed set above). Do not produce any free-form answer; "
                "the tool call IS the answer."
            ),
        })

    def hard_rules_block(self) -> str:
        return self.utils.create_section({
            "title": "HARD RULES",
            "body": (
                "1. MUST invoke `classify_intents` — never answer in free text.\n"
                "2. MUST pick category values verbatim from the closed set; "
                "values not in the set are silently dropped downstream.\n"
                "3. Be GENEROUS: when in doubt, include the category. A false "
                "positive costs the main agent a few extra tools in context; "
                "a false negative blocks resolution.\n"
                "4. Multi-intent is allowed and encouraged: «open firefox and "
                "lower the volume» → both `application_intervention` and "
                "`system_intervention`."
            ),
        })

    # --- content block ---------------------------------------------------
    def user_block(self) -> str:
        return self.utils.create_section({
            "title": "User command",
            "body": self.prompt,
        })

    # --- assembly --------------------------------------------------------
    def system_message(self) -> str:
        blocks: List[str] = [
            self.identity_block(),
            self.categories_block(),
            self.memory_block(),
            self.tool_call_block(),
            self.hard_rules_block(),
        ]
        return "\n\n".join(b for b in blocks if b)

    def user_message(self) -> str:
        return self.user_block()

    def messages(self) -> list[dict[str, str]]:
        """Ready to pass directly to ``IntentClassifier.call``."""
        return [
            {"role": "system", "content": self.system_message()},
            {"role": "user",   "content": self.user_message()},
        ]

    def tool_schema(self) -> list[dict[str, Any]]:
        """The single fake tool the classifier is forced to invoke. Constrains
        the output to a JSON array of strings drawn from the IntentEnum closed
        set — Ollama / OpenAI honour the ``enum`` in structured-output decoding."""
        return [{
            "type": "function",
            "function": {
                "name": FAKE_TOOL_NAME,
                "description": (
                    "Return the categories that cover the user's request. "
                    "One or many. Be generous — prefer one too many over one "
                    "too few."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "intents": {
                            "type": "array",
                            "items": {
                                "type": "string",
                                "enum": [i.value for i in IntentEnum],
                            },
                            "description": "Non-empty list of applicable categories.",
                        },
                    },
                    "required": ["intents"],
                },
            },
        }]

    def tool_choice(self) -> dict[str, Any]:
        """Forces the model to invoke the fake tool (no free-form responses)."""
        return {"type": "function", "function": {"name": FAKE_TOOL_NAME}}
