"""AppsTool — open allowed applications, resolving a spoken profile at runtime.

This is the node that used to be the executor's open-app path. The allowlist
check lives here: an app not in the registry is rejected, never launched.
"""

from __future__ import annotations

from backend.consts.command.tools import APPS_BY_KEY
from backend.consts.schemas import AppSpec, ToolsEnum
from backend.consts.schemas import ActionResult, ToolDefinition
from backend.platform import Platform
from backend.tools.base import Tool
from backend.tools.profiles import PROFILE_MATCH_THRESHOLD, detect_profiles, match_profile


class AppsTool(Tool):
    name = ToolsEnum.OPEN_APP

    def __init__(self, platform: Platform):
        self._platform = platform

    def run(self, args: dict[str, str]) -> ActionResult:
        spec = APPS_BY_KEY.get(args.get("app", ""))
        if spec is None:
            return ActionResult(ok=False, message=f"App no permitida: {args.get('app')}")
        profile_value, note = self._resolve_profile(spec, args.get("profile"))
        cmd = spec.command(self._platform.os_name, profile_value)
        result = self._platform.spawn(cmd, label=spec.label)
        if note and result.ok:
            return ActionResult(ok=True, message=result.message + note)
        return result

    def describe(self) -> ToolDefinition:
        return ToolDefinition(
            name=self.name.value,
            description="Abre una aplicación instalada en el sistema, con un perfil opcional.",
            parameters={
                "type": "object",
                "properties": {
                    "app": {
                        "type": "string",
                        "enum": sorted(APPS_BY_KEY),
                        "description": "Aplicación a abrir.",
                    },
                    "profile": {
                        "type": "string",
                        "description": "Perfil opcional (p. ej. nombre de perfil de navegador).",
                    },
                },
                "required": ["app"],
            },
        )

    def facts(self) -> str:
        """Apps available + the profiles detected on this machine, across all
        browsers — so the LLM can resolve 'the work browser' to a real profile."""
        lines = [f"Apps que podés abrir: {', '.join(sorted(APPS_BY_KEY))}."]
        for app_key in sorted(APPS_BY_KEY):
            profiles = detect_profiles(app_key)
            if profiles:
                lines.append(f"Perfiles de {app_key}: {', '.join(p.name for p in profiles)}.")
        return "\n".join(lines)

    def _resolve_profile(self, spec: AppSpec, spoken: str | None) -> tuple[str | None, str]:
        """Resolve a spoken profile to a real launch value via runtime detection.
        Never passes raw transcribed text to the command: the spoken name is
        fuzzy-matched against the profiles actually installed for this app."""
        if not spoken:
            return None, ""
        profiles = detect_profiles(spec.key)
        if not profiles:
            return None, ""
        match, score = match_profile(spoken, profiles)
        if match and score >= PROFILE_MATCH_THRESHOLD:
            return match.launch_value, f" · perfil {match.name}"
        return None, f" (sin perfil: no reconocí «{spoken}»)"
