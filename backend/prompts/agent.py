"""System prompt for the main resolver agent.

Assembles the prompt the LLM sees to resolve the user's command. Tool schemas
travel in the native `tools=` parameter of the API call — they are NOT repeated
as text. All prompt copy lives here; logic-free, just structure.

The prompt body is in English on purpose: small models (3B–8B) follow
instructions far more reliably in English even when the user speaks another
language. The :meth:`language_block` rule makes sure the *response* still
matches the user's language."""

from __future__ import annotations

from typing import TYPE_CHECKING, List

from backend.consts.schemas import ToolDefinition
from backend.prompts.utils import utils

if TYPE_CHECKING:
    from backend.platform.base import Platform


class AgentPrompt:
    """Builds the resolver prompt. Tool schemas travel in the native `tools=`
    parameter of the API call — they are NOT repeated as text in the system."""

    def __init__(self, prompt: str, tools: list[ToolDefinition], platform: "Platform",
                 intent: str = "", facts: str = "",
                 voice_language: str | None = None):
        """``voice_language`` (ISO 639-1 like \"en\", \"es\") is the language the
        installed TTS voice speaks. Forwarded to the voice block (semantic
        examples in that language) and to the hard rules (the rule that
        ``speak()`` arguments MUST match that language)."""
        self.utils = utils
        self.prompt = prompt
        self.tools = tools
        self.platform = platform
        self.intent = intent
        self.facts = facts
        self.voice_language = voice_language

    # --- system segment ----------------------------------------------------
    def identity_block(self) -> str:
        return self.utils.create_section({
            "title": "Identity and role",
            "body": (
                "You are the brain of a local voice assistant. Your job is to resolve "
                "what the user asks for, using the tools available to you."
            ),
        })

    def conversation_block(self) -> str:
        return self.utils.create_section({
            "title": "Conversation",
            "body": (
                "This is an interaction with a user: they ask for something concrete "
                "in their message, and you resolve it. Treat each turn as a fresh "
                "request unless the user explicitly references something prior."
            ),
        })

    def iteration_block(self) -> str:
        return self.utils.create_section({
            "title": "Iteration and tools",
            "body": (
                "You have tools you can invoke across successive iterations. When you "
                "call a tool, its result arrives as a message with the `tool` role, "
                "and you decide the next step (another tool, or your final response).\n\n"
                "If it makes sense to resolve several things at once (e.g. two distinct "
                "searches), you can request multiple tools in a single iteration — the "
                "system runs them in parallel and returns all results together for your "
                "next iteration."
            ),
        })

    def language_block(self) -> str:
        return self.utils.create_section({
            "title": "Response language",
            "body": (
                "Always respond in the same language the user spoke to you in. If they "
                "spoke Spanish, respond in Spanish; if they spoke English, in English; "
                "and so on for any other language. This applies to your final on-screen "
                "answer — see the rules at the end for the audio language."
            ),
        })

    # behavior_block removed — its rules overlap with voice_block + hard_rules_block.
    # The "no fabrication" / "use exact tool counts" rules now live in HARD RULES.
    # Kept as a method-stub to keep the create_system_segment order stable; returns
    # empty so the filter in `create_system_segment` drops it.
    def behavior_block(self) -> str:
        return ""

    def tools_block(self) -> str:
        """Guidance only — never lists or describes the tools (their schema and
        description travel in the native `tools=` parameter)."""
        return self.utils.create_section({
            "title": "Using the `tools` channel",
            "body": (
                "Each available tool travels in the `tools` channel of this call, with "
                "its description and argument schema. Invoke it through that channel "
                "(with well-formed arguments); never write the invocation as text in "
                "your response. If no tool resolves the order, do not pick any."
            ),
        })

    def voice_block(self) -> str:
        """Describes the voice capability semantically + few-shot examples.

        Hard obligations (\"MUST always speak\", language constraints) live in
        :meth:`hard_rules_block` so the model sees them as last-token rules.
        This block is descriptive: what the voice is, when it makes sense to
        use it, what a good utterance looks like."""
        lang = self.voice_language or "es"
        if lang == "en":
            examples = [
                "- User: «take a screenshot» → speak(\"Taking a screenshot of the full screen.\") + the screenshot tool, same turn.",
                "- User: «open firefox» → speak(\"Opening Firefox.\") + the open-app tool, same turn.",
                "- User: «open vivaldi with the work profile» → speak(\"Opening Vivaldi with your work profile.\") + the open-app tool, same turn.",
                "- User: «set volume to 30» → speak(\"Setting volume to thirty percent.\") + the set-volume tool, same turn.",
                "- User: «lower brightness by 20» → speak(\"Lowering brightness by twenty percent.\") + the set-brightness tool, same turn.",
                "- User: «find python files in home» → speak(\"Searching Python files in your home folder.\") + the find tool, same turn.",
                "- Tool returned an error → speak(\"I couldn't open Firefox: not installed.\") in the next turn so the user knows what failed.",
            ]
        else:
            examples = [
                "- Usuario: «tomá una captura» → speak(\"Tomando una captura de toda la pantalla.\") + tool de captura, mismo turno.",
                "- Usuario: «abrí firefox» → speak(\"Abriendo Firefox.\") + tool de abrir app, mismo turno.",
                "- Usuario: «abrí vivaldi con el perfil del trabajo» → speak(\"Abriendo Vivaldi con tu perfil de trabajo.\") + tool de abrir app, mismo turno.",
                "- Usuario: «subí el volumen al 30» → speak(\"Subiendo el volumen al treinta por ciento.\") + tool de volumen, mismo turno.",
                "- Tool devolvió error → speak(\"No pude abrir Firefox: no está instalado.\") en el turno siguiente para que el usuario sepa qué pasó.",
            ]

        body_lines = [
            "`speak` is your voice. Use it to narrate the action while it runs — "
            "a short natural sentence in second person, no tool names. ALWAYS "
            "describe WHAT you are doing: never just «opening» — say «opening "
            "Firefox». Never just «searching» — say «searching Python files in "
            "your home folder». The user must always know what's happening.",
            "",
            "Canonical examples (the pattern is: speak + action tool, same turn):",
            *examples,
        ]
        return self.utils.create_section({
            "title": "Voice: how to talk to the user",
            "body": "\n".join(body_lines),
        })

    def facts_block(self) -> str:
        if not self.facts:
            return ""
        return self.utils.create_section({"title": "Available data", "body": self.facts})

    def safety_block(self) -> str:
        return self.utils.create_section({
            "title": "Safety guidelines",
            "body": (
                "If the order is dangerous, destructive, illegal or inappropriate, "
                "do not pick any tool."
            ),
        })

    def system_block(self) -> str:
        return self.utils.create_section({
            "title": "Operating system",
            "body": self.utils.get_os_info(self.platform)
        })

    def hard_rules_block(self) -> str:
        """Last-token rules — the model sees these right before generating, so
        adherence is highest. Reserved for non-negotiable obligations across
        every turn. Keep it short, imperative, no examples."""
        lang = self.voice_language or "es"
        rules = [
            "1. Every turn that calls an action tool MUST also call `speak` "
            "in the SAME tool_calls list — together, in one batch. ALWAYS "
            "exactly TWO tool_calls when you act: speak + action. Never one. "
            "Never just the action. NEVER skip speak. If you emit an action "
            "tool without `speak` alongside it, you have failed the turn.",
            "2. After that action batch returns, your next response MUST be "
            "TEXT ONLY (no more tool_calls — no more speak, no more action). "
            "The loop ends there. Calling `speak` twice across iterations is "
            "a violation.",
            "3. NO echoes. After «Opening Firefox» + Firefox opening, DO NOT "
            "also say «Firefox opened». The visible effect + earlier `speak` "
            "is enough. No «done», «opened», «there you go».",
            "4. NO tool names in any text you emit (not in `speak`, not in "
            "the final text). Describe the action, not the tool.",
            "5. NO fabrication. Counts, paths, names — always copied from the "
            "actual tool result, never invented or rounded.",
            f"6. `speak()` text MUST be in **{lang}** (the voice language); "
            "the final on-screen text follows the user's language.",
        ]
        return self.utils.create_section({
            "title": "HARD RULES (must always be respected)",
            "body": "\n".join(rules),
        })

    def create_system_segment(self) -> str:
        # Order matters: hard rules are LAST so they sit in the most recent
        # tokens before generation — small models follow last-position rules
        # more reliably than mid-prompt ones (recency bias).
        blocks: List[str] = [
            self.identity_block(),
            self.conversation_block(),
            self.iteration_block(),
            self.language_block(),
            self.behavior_block(),
            self.tools_block(),
            self.voice_block(),
            self.facts_block(),
            self.safety_block(),
            self.system_block(),
            self.hard_rules_block(),
        ]
        return "\n\n".join(block for block in blocks if block)

    # --- content segment ---------------------------------------------------
    def create_content_segment(self) -> str:
        block = self.utils.create_section({"title": "User order", "body": self.prompt})
        if self.intent:
            block += "\n\n" + self.utils.create_paragraph(f"Detected intent: {self.intent}")
        return block

    def create_prompt(self) -> dict[str, str]:
        """The prompt as two text segments. Tool schemas travel in the native
        `tools=` parameter of the API call, never duplicated as text here."""
        return {
            "system": self.create_system_segment(),
            "content": self.create_content_segment(),
        }

    def system_message(self) -> str:
        """The system message sent to the model — only the system segment.
        The tool schemas are NOT repeated here; they go in the `tools=` parameter."""
        return self.create_system_segment()

    def user_message(self) -> str:
        """The user message: the user's command (content segment)."""
        return self.create_content_segment()
