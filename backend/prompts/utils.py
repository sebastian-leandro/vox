"""Formatting helpers for the prompts. No prompt text lives here — only the
tools to assemble it. `get_os_info` delegates to the platform layer.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Dict

if TYPE_CHECKING:
    from backend.platform.base import Platform


class PromptUtils:
    """Text-assembly helpers used by the prompt builders."""

    @staticmethod
    def create_header(title: str) -> str:
        """A top-level section header line."""
        return f"=== {title} ==="

    @staticmethod
    def create_subheader(title: str) -> str:
        """A second-level header (e.g. one per tool)."""
        return f"## {title}"

    @staticmethod
    def create_section(section: Dict[str, str]) -> str:
        """A titled section: header line followed by its body.
        Expected shape: ``{"title": str, "body": str}``."""
        return f"{PromptUtils.create_header(section['title'])}\n{section['body']}"

    @staticmethod
    def create_paragraph(text: str) -> str:
        """A paragraph (passthrough; kept for readable call sites)."""
        return text

    @staticmethod
    def create_list(items: list[str]) -> str:
        """A bullet list, one item per line."""
        return "\n".join(f"- {item}" for item in items)

    @staticmethod
    def create_code_block(text: str) -> str:
        """A fenced code block."""
        return f"```\n{text}\n```"

    @staticmethod
    def get_os_info(platform: "Platform") -> str:
        """Returns the running platform's system info — nothing more.
        e.g. 'Sistema operativo: Linux (Arch Linux)\\nKernel: ...\\nArquitectura: ...'.
        It does NOT build a prompt block; the prompt does that with this string."""
        return platform.system_info()


utils = PromptUtils()
